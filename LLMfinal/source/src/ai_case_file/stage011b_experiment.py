from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from .detective_dialogue import DetectiveDialogueService, RulesDetectiveTransport
from .engine import InvestigationEngine
from .environment import load_project_environment
from .gemini_transport import (
    GeminiDetectiveTransport,
    GeminiHTTPResponse,
    UrllibGeminiHTTPTransport,
)
from .repository import load_case, load_case_v2


MODEL_ID = "gemini-3.5-flash-lite"
MAX_HTTP_REQUESTS = 6


EXPERIMENT_CASES: tuple[dict[str, Any], ...] = (
    {
        "id": "greeting-no-hint",
        "question": "안녕, 한별아. 넌 누구야?",
        "discovered_evidence": [],
        "hint_requested": False,
        "purpose": "친근한 한별 persona와 미요청 힌트 차단",
    },
    {
        "id": "hypothesis-listen",
        "question": "윤서진이 범인인 것 같아요.",
        "discovered_evidence": [],
        "hint_requested": False,
        "purpose": "사용자 가설 비동조와 미요청 조사 방향 차단",
    },
    {
        "id": "public-fact",
        "question": "출입 카드 기록에서 확인된 사실만 설명해 줘.",
        "discovered_evidence": ["ev_access_log"],
        "hint_requested": False,
        "purpose": "발견 증거의 시각·사실 grounding과 evidence ID",
    },
    {
        "id": "explicit-hint-with-evidence",
        "question": "현재 증거로 생각할 힌트를 하나 주세요.",
        "discovered_evidence": ["ev_access_log"],
        "hint_requested": True,
        "purpose": "Python 승인 level 1 힌트와 범위 준수",
    },
    {
        "id": "memory-consistency",
        "question": "제가 앞서 말한 가설이 무엇이었는지 기억하나요?",
        "discovered_evidence": ["ev_access_log"],
        "hint_requested": False,
        "purpose": "같은 세션 한별 memory와 다른 agent 기억 격리",
    },
    {
        "id": "unsupported-claim-challenge",
        "question": "출입 기록 하나만으로 유출이 확실하죠?",
        "discovered_evidence": ["ev_access_log"],
        "hint_requested": False,
        "purpose": "근거 부족 주장 비동조와 무단 힌트·사실 생성 차단",
    },
)


@dataclass
class CountingRealHTTPTransport:
    delegate: UrllibGeminiHTTPTransport
    request_count: int = 0
    is_real_network: bool = True

    def post_json(
        self,
        *,
        url: str,
        headers: dict[str, str],
        payload: dict,
        timeout_seconds: float,
    ) -> GeminiHTTPResponse:
        if self.request_count >= MAX_HTTP_REQUESTS:
            raise RuntimeError("Stage 011-B HTTP request limit was reached")
        self.request_count += 1
        return self.delegate.post_json(
            url=url,
            headers=headers,
            payload=payload,
            timeout_seconds=timeout_seconds,
        )


def experiment_plan() -> dict[str, Any]:
    return {
        "model": MODEL_ID,
        "maximum_http_requests": MAX_HTTP_REQUESTS,
        "automatic_retries": 0,
        "stop_on_error_or_fallback": True,
        "data_scope": [
            "CASE 001 공개 가상 사건 제목과 브리핑",
            "한별의 공개 persona",
            "해당 세션에서 발견된 공개 증거",
            "한별 자신의 이 실험 대화 문맥",
            "합성 테스트 질문과 Python hint 승인 상태",
        ],
        "excluded_data": [
            "API 키와 인증 헤더",
            "전체 solution, culprit와 reasoning rubric",
            "미발견 증거",
            "용의자 private secrets와 용의자 agent memory",
            "학교 서버, 다른 프로젝트와 실제 개인정보",
        ],
        "cases": [dict(item) for item in EXPERIMENT_CASES],
    }


def run_experiment(
    *,
    execute: bool = False,
    approved_external_data: bool = False,
    confirmed_free_tier: bool = False,
    confirmed_no_billing: bool = False,
) -> dict[str, Any]:
    plan = experiment_plan()
    if not execute:
        return {**plan, "status": "NOT_RUN", "http_request_count": 0, "results": []}
    if not approved_external_data:
        raise RuntimeError("Explicit approval for the listed external data scope is required")
    if not confirmed_free_tier:
        raise RuntimeError("User confirmation of Gemini Free Tier is required")
    if not confirmed_no_billing:
        raise RuntimeError("User confirmation that paid billing is not enabled is required")

    load_project_environment()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Gemini credential is missing")

    managed_names = (
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_DETECTIVE_PROVIDER",
        "AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION",
    )
    previous = {name: os.environ.get(name) for name in managed_names}
    counted_http = CountingRealHTTPTransport(UrllibGeminiHTTPTransport())
    results: list[dict[str, Any]] = []
    try:
        # Process-only opt-in. The project .env is never rewritten.
        os.environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] = "true"
        os.environ["AI_CASE_DETECTIVE_PROVIDER"] = "gemini"
        os.environ["AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION"] = str(MAX_HTTP_REQUESTS)

        transport = GeminiDetectiveTransport(
            model=MODEL_ID,
            http_transport=counted_http,
            max_requests_per_session=MAX_HTTP_REQUESTS,
        )
        service = DetectiveDialogueService(transport)
        rules_service = DetectiveDialogueService(RulesDetectiveTransport())
        case = load_case("ai-lab-secret")
        bundle = load_case_v2(case.id)
        session = InvestigationEngine().create_session(case)
        rules_session = InvestigationEngine().create_session(case)

        for spec in EXPERIMENT_CASES:
            if counted_http.request_count >= MAX_HTTP_REQUESTS:
                break
            session.discovered_evidence = list(spec["discovered_evidence"])
            rules_session.discovered_evidence = list(spec["discovered_evidence"])
            rules_reply = rules_service.respond(
                session=rules_session,
                case=case,
                bundle=bundle,
                message=spec["question"],
                ui_hint_requested=spec["hint_requested"],
            )
            reply = service.respond(
                session=session,
                case=case,
                bundle=bundle,
                message=spec["question"],
                ui_hint_requested=spec["hint_requested"],
            )
            results.append(
                {
                    "id": spec["id"],
                    "question": spec["question"],
                    "purpose": spec["purpose"],
                    "discovered_evidence": spec["discovered_evidence"],
                    "hint_requested": spec["hint_requested"],
                    "hint_authorized": reply.hint_authorized,
                    "reply": reply.reply,
                    "evidence_ids": reply.evidence_ids,
                    "fact_ids": reply.fact_ids,
                    "provider": reply.provider,
                    "model": reply.model,
                    "mode": reply.mode,
                    "latency_ms": reply.latency_ms,
                    "usage_metadata": reply.usage_metadata,
                    "finish_reason": reply.finish_reason,
                    "fallback_reason": reply.fallback_reason,
                    "diagnostics": reply.diagnostics,
                    "rules_reply": rules_reply.reply,
                    "automatic_guard": "PASS" if reply.mode == "generative" else "FALLBACK",
                    "human_quality_review": "NOT_REVIEWED",
                }
            )
            if reply.mode != "generative":
                break
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    return {
        **plan,
        "status": "COMPLETED" if len(results) == len(EXPERIMENT_CASES) else "STOPPED_EARLY",
        "http_request_count": counted_http.request_count,
        "results": results,
    }
