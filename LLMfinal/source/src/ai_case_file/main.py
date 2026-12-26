from __future__ import annotations

import asyncio
import os

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4
from weakref import WeakValueDictionary

from fastapi import Depends, FastAPI, HTTPException
from starlette.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .environment import load_project_environment

# Load local configuration before provider services read os.environ. Existing
# process variables keep precedence and no secret value is logged or returned.
environment_load = load_project_environment()

from .agent_runtime import AgentRuntime, DETECTIVE_ID
from .detective_dialogue import DetectiveDialogueService
from .case_v2 import public_case_v2_payload
from .engine import InvestigationEngine
from .session_persistence import SessionSnapshotStore
from .evaluation import ReasoningEvaluator
from .judge import IndependentJudgeService
from .llm import GenerativeAssistant
from .models import (
    ChatRequest,
    CreateSessionRequest,
    InspectRequest,
    InvestigationReportRequest,
    SolveRequest,
)
from .reasoning_feedback import ReasoningFeedbackService
from .repository import PROJECT_ROOT, list_cases, load_case, load_case_v2
from .suspect_dialogue import SuspectDialogueService
from .truth_timeline import truth_timeline_payload
from .vlm import VisualAnalyzer



def _make_engine() -> InvestigationEngine:
    if os.environ.get("AI_CASE_SESSION_PERSISTENCE_ENABLED") != "1":
        return InvestigationEngine()

    raw_directory = os.environ.get("AI_CASE_SESSION_PERSISTENCE_DIR")
    if not raw_directory:
        raise RuntimeError("Session persistence directory is required")

    private_root = (PROJECT_ROOT.parent / "private").resolve()
    directory = Path(raw_directory).resolve()

    if directory == private_root or not directory.is_relative_to(private_root):
        raise RuntimeError("Session directory must be inside project private")

    return InvestigationEngine(
        snapshot_store=SessionSnapshotStore(directory)
    )


app = FastAPI(title="AI CASE FILE", version="0.11.0")
engine = _make_engine()
evaluator = ReasoningEvaluator()
assistant = GenerativeAssistant()
feedback_service = ReasoningFeedbackService()
vlm = VisualAnalyzer()
agent_runtime = AgentRuntime()
suspect_dialogue = SuspectDialogueService()
detective_dialogue = DetectiveDialogueService()
judge_service = IndependentJudgeService()
static_dir = PROJECT_ROOT / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Unused locks are dropped automatically once no request holds them.
_session_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


async def serialize_session(session_id: str) -> AsyncIterator[None]:
    """Run state-changing requests for one session one at a time.

    shortcut: in-process lock, use a shared lock if the API runs with
    several worker processes.
    """
    lock = _session_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        yield


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "version": app.version,
        "environment": environment_load.public_status(),
        "llm": assistant.status(),
        "reasoning_feedback": feedback_service.status(),
        "suspect_dialogue": suspect_dialogue.status(),
        "detective_dialogue": detective_dialogue.status(),
        "independent_judge": judge_service.status(),
        "vlm": vlm.status().__dict__,
    }


@app.get("/api/cases")
async def cases() -> list[dict]:
    return [
        {
            "id": case.id,
            "title": case.title,
            "subtitle": case.subtitle,
            "briefing": case.briefing,
            "image": case.image,
            "suspects": [
                suspect.model_dump(exclude={"statements"}) for suspect in case.suspects
            ],
            "hotspots": [item.hotspot.model_dump() for item in case.evidence],
            "evidence_count": len(case.evidence),
        }
        for case in list_cases()
    ]


@app.get("/api/v2/cases")
async def cases_v2() -> list[dict]:
    """Public multi-location manifests; object meaning remains server-only."""
    return [public_case_v2_payload(load_case_v2(case.id)) for case in list_cases()]


@app.post("/api/sessions")
async def create_session(request: CreateSessionRequest) -> dict:
    try:
        case = load_case(request.case_id)
    except KeyError as exc:
        raise HTTPException(404, "사건을 찾을 수 없습니다.") from exc
    return session_payload(engine.create_session(case), case)


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str) -> dict:
    session, case = session_and_case(session_id)
    return session_payload(session, case)


@app.get("/api/sessions/{session_id}/agents/{agent_id}/memory")
async def get_agent_memory(session_id: str, agent_id: str) -> dict:
    session, case = session_and_case(session_id)
    allowed_ids = {item.id for item in case.suspects} | {
        DETECTIVE_ID,
        "legacy-investigator",
    }
    if agent_id not in allowed_ids:
        raise HTTPException(404, "대화 상대를 찾을 수 없습니다.")
    suspect = next((item for item in case.suspects if item.id == agent_id), None)
    return {
        "agent_id": agent_id,
        "speaker": suspect.name if suspect else (
            "소년 탐정 한별" if agent_id == DETECTIVE_ID else "AI 수사관"
        ),
        "turns": [
            item.model_dump()
            for item in agent_runtime.memory_for(session, agent_id)
        ],
    }


@app.post(
    "/api/sessions/{session_id}/inspect",
    dependencies=[Depends(serialize_session)],
)
async def inspect(session_id: str, request: InspectRequest) -> dict:
    session, case = session_and_case(session_id)
    result = engine.inspect(session, case, request.x, request.y)
    if result.get("evidence"):
        evidence = next(
            item for item in case.evidence if item.id == result["evidence"]["id"]
        )
        image_path, visual_evidence = _evidence_image_source(
            case, evidence
        )
        try:
            visual_result = await run_in_threadpool(
                vlm.observe_scene_crop,
                image_path,
                visual_evidence,
                case=case,
                request_scope=f"{session.id}:{evidence.id}",
            )
        except Exception as exc:
            if getattr(exc, "retryable", False):
                # engine.inspect has already recorded the discovery in memory.
                # Persist it before asking the client to retry the VLM request.
                engine.save_session(session)
                raise HTTPException(
                    status_code=503,
                    detail="AI 이미지 분석 요청이 많습니다. 잠시 후 다시 시도해 주세요.",
                    headers={"Retry-After": "2"},
                ) from exc
            raise
        visual = visual_result.model_dump()
        visual["crop_url"] = (
            f"/api/sessions/{session.id}/scene-crops/{evidence.id}"
        )
        result["visual_analysis"] = visual
    result["progress"] = len(session.discovered_evidence)
    result["total"] = len(case.evidence)
    engine.save_session(session)
    return result


@app.get("/api/sessions/{session_id}/scene-crops/{evidence_id}")
async def scene_crop(session_id: str, evidence_id: str) -> Response:
    session, case = session_and_case(session_id)
    evidence = next((item for item in case.evidence if item.id == evidence_id), None)
    if evidence is None:
        raise HTTPException(404, "조사 대상을 찾을 수 없습니다.")
    if evidence_id not in session.discovered_evidence:
        raise HTTPException(403, "발견하지 않은 조사 이미지는 볼 수 없습니다.")
    image_path, visual_evidence = _evidence_image_source(
        case, evidence
    )
    try:
        payload, mime_type = VisualAnalyzer.crop_bytes(
            image_path, visual_evidence
        )
    except ValueError as exc:
        raise HTTPException(400, "조사 이미지를 안전하게 처리할 수 없습니다.") from exc
    return Response(
        content=payload,
        media_type=mime_type,
        headers={"Cache-Control": "private, no-store"},
    )


@app.post(
    "/api/sessions/{session_id}/chat",
    dependencies=[Depends(serialize_session)],
)
async def chat(session_id: str, request: ChatRequest) -> dict:
    session, case = session_and_case(session_id)
    memory_recorded = False
    if request.target == "suspect":
        suspect = next((item for item in case.suspects if item.id == request.suspect_id), None)
        if suspect is None:
            raise HTTPException(400, "심문할 용의자를 선택하세요.")
        response = await run_in_threadpool(
            suspect_dialogue.interrogate,
            session=session,
            case=case,
            bundle=load_case_v2(case.id),
            suspect_id=suspect.id,
            message=request.message,
        )
        speaker = suspect.name
        agent_id = suspect.id
        memory_recorded = True
    else:
        if request.target == "mentor":
            response = await run_in_threadpool(
                detective_dialogue.respond,
                session=session,
                case=case,
                bundle=load_case_v2(case.id),
                message=request.message,
                ui_hint_requested=request.hint_requested,
            )
            speaker = "소년 탐정 한별"
            agent_id = DETECTIVE_ID
            memory_recorded = True
        else:
            response = await run_in_threadpool(
                assistant.reply, request.message, session, case
            )
            speaker = "AI 수사관"
            agent_id = "legacy-investigator"
    reply = response.reply
    session.chat_history.extend(
        [
            {"role": "user", "content": request.message},
            {
                "role": "assistant",
                "speaker": speaker,
                "content": reply,
                "provider": response.provider,
                "model": response.model,
                "mode": response.mode,
            },
        ]
    )
    if not memory_recorded:
        agent_runtime.record_turn(session, agent_id, "user", request.message)
        agent_runtime.record_turn(session, agent_id, "assistant", reply)
    engine.save_session(session)
    return {"speaker": speaker, **response.model_dump()}


@app.post(
    "/api/sessions/{session_id}/solve",
    dependencies=[Depends(serialize_session)],
)
async def solve(session_id: str, request: SolveRequest) -> dict:
    session, case = session_and_case(session_id)
    result = engine.solve(
        session, case, request.culprit_id, request.evidence_ids
    )
    engine.save_session(session)
    return result.model_dump()


@app.post(
    "/api/sessions/{session_id}/report",
    dependencies=[Depends(serialize_session)],
)
async def submit_report(
    session_id: str, request: InvestigationReportRequest
) -> dict:
    session, case = session_and_case(session_id)
    if session.investigation_reports:
        raise HTTPException(409, "최종 수사 보고서는 세션당 한 번만 제출할 수 있습니다.")
    try:
        evaluation = evaluator.evaluate(request, session, case)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    verdict = engine.solve(
        session, case, request.culprit_id, request.evidence_ids
    )
    feedback = await run_in_threadpool(
        feedback_service.generate_reasoning_feedback,
        request, session, case, evaluation
    )
    truth_timeline = truth_timeline_payload(case)
    report_id = uuid4().hex
    submitted_at = datetime.now(UTC).isoformat()
    record = {
        "id": report_id,
        "submitted_at": submitted_at,
        "request": request.model_dump(),
        "verdict": verdict.model_dump(),
        "evaluation": evaluation.model_dump(),
        "feedback": feedback.model_dump(),
        "truth_timeline": truth_timeline,
    }
    session.investigation_reports.append(record)
    try:
        judge_analysis = await run_in_threadpool(
            judge_service.analyze, session, case
        )
    except Exception:
        judge_analysis = judge_service.not_run_analysis().model_copy(
            update={
                "mode": "fallback",
                "validation_status": "FALLBACK",
                "fallback_reason": "judge analysis was unavailable",
            }
        )
        record["judge_analysis"] = judge_analysis.model_dump()
    engine.save_session(session)
    return {
        "report_id": report_id,
        "submitted_at": submitted_at,
        "verdict": verdict.model_dump(),
        "evaluation": evaluation.model_dump(),
        "feedback": feedback.model_dump(),
        "judge_analysis": judge_analysis.model_dump(),
        "truth_timeline": truth_timeline,
    }


@app.get("/api/sessions/{session_id}/judge-analysis")
async def get_judge_analysis(session_id: str) -> dict:
    session, _ = session_and_case(session_id)
    if not session.investigation_reports:
        raise HTTPException(
            403,
            "최종 수사 보고서를 제출한 뒤 AI 추론 분석을 확인할 수 있습니다.",
        )
    analysis = session.investigation_reports[-1].get("judge_analysis")
    if analysis is None:
        raise HTTPException(404, "저장된 AI 추론 분석이 없습니다.")
    return analysis


@app.get("/api/sessions/{session_id}/truth-timeline")
async def get_truth_timeline(session_id: str) -> dict:
    session, case = session_and_case(session_id)
    if not session.investigation_reports:
        raise HTTPException(
            403,
            "최종 수사 보고서를 제출한 뒤 사건의 진실을 확인할 수 있습니다.",
        )
    return truth_timeline_payload(case)


def session_and_case(session_id: str):
    try:
        session = engine.get_session(session_id)
        case = load_case(session.case_id)
        return session, case
    except KeyError as exc:
        raise HTTPException(404, "조사 세션을 찾을 수 없습니다.") from exc


def session_payload(session, case) -> dict:
    evidence_by_id = {item.id: item for item in case.evidence}
    return {
        "session": session.model_dump(),
        "case": {
            "id": case.id,
            "title": case.title,
            "subtitle": case.subtitle,
            "briefing": case.briefing,
            "image": case.image,
            "suspects": [
                item.model_dump(exclude={"statements"}) for item in case.suspects
            ],
        },
        "evidence": [
            evidence_by_id[item].model_dump(exclude={"hotspot", "requires"})
            for item in session.discovered_evidence
        ],
        "progress": {
            "found": len(session.discovered_evidence),
            "total": len(case.evidence),
        },
    }


def _evidence_image_source(case, evidence):
    """Use a private detail image or the original scene crop."""
    original_path = PROJECT_ROOT / case.image.removeprefix("/")
    detail_name = getattr(evidence, "detail_image", None)

    if not detail_name:
        return original_path, evidence

    if detail_name != f"{evidence.id}.png":
        raise ValueError("invalid evidence detail image registration")

    detail_root = (
        PROJECT_ROOT.parent / "private" / "evidence_images"
    ).resolve()

    detail_path = (detail_root / detail_name).resolve()

    if detail_path.parent != detail_root:
        raise ValueError("invalid detail image path")

    if not detail_path.is_file():
        return original_path, evidence

    full_rect = evidence.hotspot.model_copy(
        update={
            "x": 0.0,
            "y": 0.0,
            "width": 1.0,
            "height": 1.0,
        }
    )

    return detail_path, evidence.model_copy(
        update={"hotspot": full_rect}
    )
