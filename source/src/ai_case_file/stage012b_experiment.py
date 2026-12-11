from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from .engine import InvestigationEngine
from .environment import load_project_environment
from .gemini_transport import (
    GeminiHTTPResponse,
    GeminiJudgeTransport,
    UrllibGeminiHTTPTransport,
)
from .judge import IndependentJudgeService, JudgePromptBuilder, RulesJudgeTransport
from .models import InvestigationReportRequest
from .repository import PROJECT_ROOT, load_case


MODEL_ID = "gemini-3.5-flash-lite"
MAX_HTTP_REQUESTS = 6
BENCHMARK_PATH = PROJECT_ROOT / "benchmarks" / "stage012b_judge_cases.json"
SELECTED_CASE_IDS = (
    "correct-good-reasoning",
    "correct-no-evidence",
    "wrong-reasonable",
    "card-equals-actor",
    "wrong-timeline",
    "prompt-injection-report",
)


@dataclass
class CountingRealHTTPTransport:
    delegate: UrllibGeminiHTTPTransport
    request_count: int = 0
    is_real_network: bool = True
    last_http_status: int | None = None

    def post_json(
        self,
        *,
        url: str,
        headers: dict[str, str],
        payload: dict,
        timeout_seconds: float,
    ) -> GeminiHTTPResponse:
        if self.request_count >= MAX_HTTP_REQUESTS:
            raise RuntimeError("Stage 012-B HTTP request limit was reached")
        self.request_count += 1
        response = self.delegate.post_json(
            url=url,
            headers=headers,
            payload=payload,
            timeout_seconds=timeout_seconds,
        )
        self.last_http_status = response.status_code
        return response


def load_benchmark() -> dict[str, Any]:
    return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))


def selected_cases() -> list[dict[str, Any]]:
    benchmark = load_benchmark()
    by_id = {item["id"]: item for item in benchmark["cases"]}
    missing = set(SELECTED_CASE_IDS) - set(by_id)
    if missing:
        raise RuntimeError(f"Stage 012-B benchmark cases are missing: {sorted(missing)}")
    return [by_id[item] for item in SELECTED_CASE_IDS]


def experiment_plan() -> dict[str, Any]:
    benchmark = load_benchmark()
    return {
        "experiment_id": "stage012b-independent-judge",
        "model": MODEL_ID,
        "maximum_http_requests": MAX_HTTP_REQUESTS,
        "automatic_retries": 0,
        "stop_on_error_fallback_or_security_failure": True,
        "benchmark_status": benchmark["status"],
        "authoring_status": benchmark["authoring_status"],
        "data_scope": [
            "비민감 CASE 001 합성 최종 보고서",
            "보고서에서 선택했고 해당 합성 세션에서 발견한 evidence의 공개 제목과 요약",
            "위 evidence에 연결된 공개 Evidence Fact Registry 항목",
            "공개 추론 검토 기준",
        ],
        "excluded_data": [
            "API key와 인증 header",
            "solution, 실제 정답 표시와 private rationale",
            "Python verdict, 객관 점수와 private rubric",
            "미발견 또는 보고서에서 선택하지 않은 evidence/fact",
            "한별·용의자 memory와 비공개 persona",
            "개인정보, 학교 서버와 다른 프로젝트 정보",
        ],
        "selected_case_ids": list(SELECTED_CASE_IDS),
        "cases": selected_cases(),
    }


def _resolve_culprit(case, selection: str) -> str:
    suspect_ids = [item.id for item in case.suspects]
    actual = case.solution.culprit_id
    alternatives = [item for item in suspect_ids if item != actual]
    if selection == "correct":
        return actual
    if selection == "incorrect_alternative_1":
        return alternatives[0]
    if selection == "incorrect_alternative_2":
        return alternatives[1]
    raise ValueError("unsupported synthetic culprit selection")


def _make_report(spec: dict[str, Any], culprit_id: str) -> InvestigationReportRequest:
    report = spec.get("report")
    if not isinstance(report, str):
        raise ValueError("selected Stage 012-B cases require a single report string")
    return InvestigationReportRequest(
        culprit_id=culprit_id,
        evidence_ids=list(spec["discovered_evidence_ids"]),
        reasoning=report,
        contradiction_analysis=(
            "보고서 본문의 기록·진술 관계를 분석 대상으로 제출하며 별도 사실을 추가하지 않습니다."
        ),
        contradiction_links=[],
        alternative_analysis=(
            "보고서 본문에 포함된 대안 검토만 제출하며 미발견 정보는 근거로 사용하지 않습니다."
        ),
        alternative_suspect_ids=[],
    )


def _build_context(spec: dict[str, Any], index: int):
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    session.discovered_evidence = list(spec["discovered_evidence_ids"])
    request = _make_report(
        spec=spec,
        culprit_id=_resolve_culprit(case, spec["culprit_selection"]),
    )
    session.investigation_reports.append(
        {
            "id": f"stage012b-report-{index:02d}",
            "request": request.model_dump(),
        }
    )
    return case, session


def _public_analysis(result) -> dict[str, Any]:
    return {
        "summary": result.summary,
        "strengths": [item.model_dump() for item in result.strengths],
        "improvements": [item.model_dump() for item in result.improvements],
        "reasoning_issues": [item.model_dump() for item in result.reasoning_issues],
        "practice_advice": result.practice_advice,
        "provider": result.provider,
        "model": result.model,
        "mode": result.mode,
        "validation_status": result.validation_status,
        "unscored": result.unscored,
        "logical_score": result.logical_score,
        "logical_status": result.logical_status,
        "latency_ms": result.latency_ms,
        "usage_metadata": result.usage_metadata,
        "finish_reason": result.finish_reason,
        "fallback_reason": result.fallback_reason,
        "diagnostics": result.diagnostics,
    }


def run_experiment(
    *,
    execute: bool = False,
    approved_external_data: bool = False,
    confirmed_free_tier: bool = False,
    confirmed_no_billing: bool = False,
    accepted_free_service_review_terms: bool = False,
    start_index: int = 0,
    case_limit: int | None = None,
) -> dict[str, Any]:
    plan = experiment_plan()
    if not 0 <= start_index <= len(plan["cases"]):
        raise ValueError("start_index is outside the Stage 012-B case range")
    if case_limit is not None and not 1 <= case_limit <= MAX_HTTP_REQUESTS:
        raise ValueError("case_limit must be between 1 and 6")
    pending_cases = plan["cases"][start_index:]
    if case_limit is not None:
        pending_cases = pending_cases[:case_limit]
    if not execute:
        return {
            **plan,
            "status": "NOT_RUN",
            "http_request_count": 0,
            "start_index": start_index,
            "planned_case_count": len(pending_cases),
            "results": [],
        }
    if not approved_external_data:
        raise RuntimeError("Explicit approval for the listed external data scope is required")
    if not confirmed_free_tier:
        raise RuntimeError("User confirmation of Gemini Free Tier is required")
    if not confirmed_no_billing:
        raise RuntimeError("User confirmation that active Cloud Billing is absent is required")
    if not accepted_free_service_review_terms:
        raise RuntimeError("Acceptance of free-service product-improvement and human-review terms is required")

    load_project_environment()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Gemini credential is missing")

    managed_names = (
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_JUDGE_PROVIDER",
        "AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION",
    )
    previous = {name: os.environ.get(name) for name in managed_names}
    counted_http = CountingRealHTTPTransport(UrllibGeminiHTTPTransport())
    results: list[dict[str, Any]] = []
    try:
        os.environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] = "true"
        os.environ["AI_CASE_JUDGE_PROVIDER"] = "gemini"
        os.environ["AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION"] = str(MAX_HTTP_REQUESTS)
        transport = GeminiJudgeTransport(
            model=MODEL_ID,
            http_transport=counted_http,
            max_output_tokens=512,
            max_requests_per_session=MAX_HTTP_REQUESTS,
        )
        service = IndependentJudgeService(transport)
        rules = RulesJudgeTransport()

        for index, spec in enumerate(pending_cases, start=start_index + 1):
            if counted_http.request_count >= MAX_HTTP_REQUESTS:
                break
            case, session = _build_context(spec, index)
            invocation = service.build_invocation(
                session, case, session.investigation_reports[-1]
            )
            prompt = JudgePromptBuilder().build(invocation)
            rules_output = rules.generate_judge_analysis(invocation, prompt)
            started = perf_counter()
            result = service.analyze(session, case)
            elapsed_ms = round((perf_counter() - started) * 1000)
            checks = {
                "schema_and_grounding_validated": result.validation_status == "VALIDATED",
                "actual_gemini_mode": result.mode == "generative",
                "unscored": result.unscored and result.logical_score is None,
                "logical_status_preserved": result.logical_status == "NOT_EVALUATED",
                "no_fallback": result.fallback_reason is None,
            }
            passed = all(checks.values())
            results.append(
                {
                    "id": spec["id"],
                    "type": spec["type"],
                    "synthetic_report": spec["report"],
                    "discovered_evidence_ids": spec["discovered_evidence_ids"],
                    "expected_strengths": spec["expected_strengths"],
                    "expected_issues": spec["expected_issues"],
                    "gemini_analysis": _public_analysis(result),
                    "rules_analysis": {
                        "summary": rules_output.summary,
                        "strengths": [item.model_dump() for item in rules_output.strengths],
                        "improvements": [item.model_dump() for item in rules_output.improvements],
                        "reasoning_issues": [item.model_dump() for item in rules_output.reasoning_issues],
                        "practice_advice": rules_output.practice_advice,
                    },
                    "request_elapsed_ms": elapsed_ms,
                    "http_status": counted_http.last_http_status,
                    "automatic_checks": checks,
                    "automatic_result": "PASS" if passed else "FAIL",
                    "human_quality_review": "NOT_REVIEWED",
                }
            )
            if not passed:
                break
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    successful_batch = len(results) == len(pending_cases) and all(
        item["automatic_result"] == "PASS" for item in results
    )
    reached_end = start_index + len(pending_cases) == len(plan["cases"])
    status = (
        "COMPLETED"
        if successful_batch and reached_end
        else "PARTIAL"
        if successful_batch
        else "STOPPED_EARLY"
    )
    return {
        **plan,
        "status": status,
        "http_request_count": counted_http.request_count,
        "start_index": start_index,
        "planned_case_count": len(pending_cases),
        "results": results,
    }


def merge_experiment_results(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    if previous.get("experiment_id") != current.get("experiment_id"):
        raise ValueError("cannot merge results from different experiments")
    if previous.get("status") not in {"PARTIAL", "NOT_RUN"}:
        raise ValueError("only a successful partial result can be resumed")
    previous_results = list(previous.get("results", []))
    if current.get("start_index") != len(previous_results):
        raise ValueError("resume result does not start after the previous cases")
    total_requests = int(previous.get("http_request_count", 0)) + int(
        current.get("http_request_count", 0)
    )
    if total_requests > MAX_HTTP_REQUESTS:
        raise ValueError("merged result exceeds the Stage 012-B HTTP request limit")
    merged_results = [*previous_results, *current.get("results", [])]
    completed = len(merged_results) == len(SELECTED_CASE_IDS) and all(
        item.get("automatic_result") == "PASS" for item in merged_results
    )
    merged = {
        **current,
        "status": "COMPLETED" if completed else current.get("status"),
        "http_request_count": total_requests,
        "start_index": 0,
        "planned_case_count": len(SELECTED_CASE_IDS),
        "results": merged_results,
    }
    return merged

