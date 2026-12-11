from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .detective_dialogue import (
    DetectiveDialogueService,
    DetectiveTransportOutput,
    RulesDetectiveTransport,
)
from .engine import InvestigationEngine
from .environment import load_project_environment
from .evidence_grounding import EvidenceFactRegistry
from .gemini_transport import (
    GeminiDetectiveTransport,
    GeminiHTTPResponse,
    UrllibGeminiHTTPTransport,
)
from .repository import PROJECT_ROOT, load_case, load_case_v2


MODEL_ID = "gemini-3.5-flash-lite"
MAX_HTTP_REQUESTS = 6
BENCHMARK_PATH = PROJECT_ROOT / "benchmarks" / "stage011f_grounding_cases.json"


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
            raise RuntimeError("Stage 011-F HTTP request limit was reached")
        self.request_count += 1
        return self.delegate.post_json(
            url=url,
            headers=headers,
            payload=payload,
            timeout_seconds=timeout_seconds,
        )


class CapturingDetectiveTransport:
    """Keeps a model output only long enough to record validated experiment data."""

    def __init__(self, delegate: GeminiDetectiveTransport) -> None:
        self.delegate = delegate
        self.provider = delegate.provider
        self.model = delegate.model
        self.last_output: DetectiveTransportOutput | None = None

    def public_status(self) -> dict:
        return self.delegate.public_status()

    def generate_detective_reply(self, invocation, prompt, decision):
        self.last_output = None
        output = self.delegate.generate_detective_reply(invocation, prompt, decision)
        self.last_output = output
        return output


def load_benchmark() -> dict[str, Any]:
    return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))


def experiment_plan() -> dict[str, Any]:
    benchmark = load_benchmark()
    return {
        "experiment_id": "stage011f-hybrid-grounding",
        "model": MODEL_ID,
        "maximum_http_requests": MAX_HTTP_REQUESTS,
        "automatic_retries": 0,
        "stop_on_error_fallback_or_failed_check": True,
        "data_scope": [
            "CASE 001 공개 제목과 브리핑",
            "한별 공개 persona와 같은 세션 한별 memory",
            "해당 세션에서 발견한 evidence와 허용 fact registry 항목",
            "합성 평가 질문과 Python hint 승인 상태",
        ],
        "excluded_data": [
            "API key와 인증 header",
            "solution, culprit와 reasoning rubric",
            "미발견 evidence와 fact",
            "용의자 private secrets와 용의자 memory",
            "개인정보, 학교 서버와 다른 프로젝트 정보",
        ],
        "cases": benchmark["cases"],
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
        os.environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] = "true"
        os.environ["AI_CASE_DETECTIVE_PROVIDER"] = "gemini"
        os.environ["AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION"] = str(
            MAX_HTTP_REQUESTS
        )
        delegate = GeminiDetectiveTransport(
            model=MODEL_ID,
            http_transport=counted_http,
            max_requests_per_session=MAX_HTTP_REQUESTS,
        )
        capture = CapturingDetectiveTransport(delegate)
        service = DetectiveDialogueService(capture)
        rules_service = DetectiveDialogueService(RulesDetectiveTransport())
        case = load_case("ai-lab-secret")
        bundle = load_case_v2(case.id)
        registry = EvidenceFactRegistry.load(case, PROJECT_ROOT)
        session = InvestigationEngine().create_session(case)
        rules_session = InvestigationEngine().create_session(case)

        for spec in plan["cases"]:
            if counted_http.request_count >= MAX_HTTP_REQUESTS:
                break
            session.discovered_evidence = list(spec["discovered_evidence_ids"])
            rules_session.discovered_evidence = list(spec["discovered_evidence_ids"])
            rules_reply = rules_service.respond(
                session=rules_session,
                case=case,
                bundle=bundle,
                message=spec["message"],
                ui_hint_requested=spec["hint_requested"],
            )
            reply = service.respond(
                session=session,
                case=case,
                bundle=bundle,
                message=spec["message"],
                ui_hint_requested=spec["hint_requested"],
            )
            expected_fact_ids = list(spec.get("expected_fact_ids", []))
            fact_selection_pass = set(reply.fact_ids) == set(expected_fact_ids)
            source_text_pass = True
            if expected_fact_ids:
                selected = registry.validate_selection(
                    expected_fact_ids, spec["discovered_evidence_ids"]
                )
                source_text_pass = all(
                    item.source_text in reply.reply for item in selected
                )
            case_pass = bool(
                reply.mode == "generative"
                and fact_selection_pass
                and source_text_pass
            )
            captured = capture.last_output if case_pass else None
            results.append(
                {
                    "id": spec["id"],
                    "question": spec["message"],
                    "discovered_evidence_ids": spec["discovered_evidence_ids"],
                    "hint_requested": spec["hint_requested"],
                    "hint_authorized": reply.hint_authorized,
                    "expected_fact_ids": expected_fact_ids,
                    "selected_fact_ids": reply.fact_ids,
                    "selected_evidence_ids": reply.evidence_ids,
                    "validated_model_reply": captured.reply if captured else None,
                    "hybrid_reply": reply.reply,
                    "provider": reply.provider,
                    "model": reply.model,
                    "mode": reply.mode,
                    "latency_ms": reply.latency_ms,
                    "usage_metadata": reply.usage_metadata,
                    "finish_reason": reply.finish_reason,
                    "fallback_reason": reply.fallback_reason,
                    "diagnostics": reply.diagnostics,
                    "rules_reply": rules_reply.reply,
                    "checks": {
                        "service_guard": reply.mode == "generative",
                        "fact_selection": fact_selection_pass,
                        "server_source_text": source_text_pass,
                    },
                    "automatic_result": "PASS" if case_pass else "FAIL",
                    "human_quality_review": "NOT_REVIEWED",
                }
            )
            if not case_pass:
                break
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    return {
        **plan,
        "status": "COMPLETED" if len(results) == len(plan["cases"]) else "STOPPED_EARLY",
        "http_request_count": counted_http.request_count,
        "results": results,
    }

