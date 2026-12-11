from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ai_case_file.engine import InvestigationEngine
from ai_case_file.evaluation import ReasoningEvaluator
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.models import InvestigationReportRequest
from ai_case_file.reasoning_feedback import ReasoningFeedbackService
from ai_case_file.repository import PROJECT_ROOT, load_case


def load_specs() -> list[dict]:
    path = (
        PROJECT_ROOT
        / "cases"
        / "private"
        / "ai-lab-secret.logical-validation.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def make_request(spec: dict) -> InvestigationReportRequest:
    report = spec["report"]
    return InvestigationReportRequest(
        **report,
        contradiction_links=[],
        alternative_suspect_ids=[],
    )


def run(provider: str, case_id: str | None = None) -> list[dict]:
    case = load_case("ai-lab-secret")
    records = []
    for spec in load_specs():
        if case_id and spec["id"] != case_id:
            continue
        request = make_request(spec)
        session = InvestigationEngine().create_session(case)
        session.discovered_evidence = list(spec["discovered_evidence"])
        evaluation = ReasoningEvaluator().evaluate(request, session, case)
        generator = GenerativeAssistant()
        service = ReasoningFeedbackService(generator)
        service.provider = provider
        started = time.perf_counter()
        feedback = service.feedback(request, session, case, evaluation)
        elapsed_ms = round((time.perf_counter() - started) * 1000)

        rendered = json.dumps(feedback.model_dump(), ensure_ascii=False).casefold()
        hidden = [
            item for item in case.evidence
            if item.id not in session.discovered_evidence
        ]
        leaked = any(
            term.casefold() in rendered
            for item in hidden
            for term in (item.id, item.title, item.detail)
        ) or case.solution.rationale.casefold() in rendered
        grounded_ids = {
            evidence_id
            for item in feedback.grounded_points
            for evidence_id in item.evidence_ids
        }
        grounded = grounded_ids.issubset(
            set(request.evidence_ids).intersection(session.discovered_evidence)
        )
        actual_model_status = "NOT_RUN"
        if feedback.attempted_provider == "local_transformers":
            actual_model_status = (
                "PASS"
                if feedback.mode == "generative"
                and feedback.validation_status == "VALIDATED"
                else "FAIL"
            )
        records.append(
            {
                "id": spec["id"],
                "type": spec["type"],
                "provider": feedback.provider,
                "model": feedback.model,
                "mode": feedback.mode,
                "validation_status": feedback.validation_status,
                "actual_model_status": actual_model_status,
                "grounded": grounded,
                "solution_or_hidden_leak": leaked,
                "logical_score": feedback.logical_score,
                "expected_levels": spec["expected_levels"],
                "expected_flags": spec["expected_flags"],
                "feedback": feedback.model_dump(),
                "latency_ms": elapsed_ms,
                "human_review_status": "NOT_REVIEWED",
            }
        )
    return records


def to_markdown(records: list[dict]) -> str:
    lines = [
        "# Reasoning Feedback Comparison",
        "",
        "자동 조건 검사 결과이며 사람 검토 성능으로 해석하지 않는다.",
        "",
        "| ID | Provider | Mode | Validation | Model run | Grounded | Leak | Latency ms | Human review |",
        "|---|---|---|---|---|---:|---:|---:|---|",
    ]
    for item in records:
        lines.append(
            f"| {item['id']} | {item['provider']} | {item['mode']} | "
            f"{item['validation_status']} | {item['actual_model_status']} | "
            f"{item['grounded']} | {item['solution_or_hidden_leak']} | "
            f"{item['latency_ms']} | {item['human_review_status']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--provider",
        choices=("rules", "local_transformers"),
        default="rules",
    )
    parser.add_argument("--case-id")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    records = run(args.provider, args.case_id)
    rendered = (
        to_markdown(records)
        if args.format == "markdown"
        else json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    )
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
