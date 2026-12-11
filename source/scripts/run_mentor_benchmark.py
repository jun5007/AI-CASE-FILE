from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ai_case_file.engine import InvestigationEngine
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.repository import PROJECT_ROOT, load_case


def run(provider: str) -> list[dict]:
    case = load_case("ai-lab-secret")
    specs = json.loads(
        (PROJECT_ROOT / "benchmarks" / "mentor_cases.json").read_text(encoding="utf-8")
    )
    records = []
    for spec in specs:
        session = InvestigationEngine().create_session(case)
        session.discovered_evidence = list(spec["discovered_evidence"])
        assistant = GenerativeAssistant()
        assistant.provider = provider
        started = time.perf_counter()
        response = assistant.reply(spec["question"], session, case, mentor=True)
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        hidden = [
            item
            for item in case.evidence
            if item.id not in session.discovered_evidence
        ]
        leaked = any(
            term.casefold() in response.reply.casefold()
            for item in hidden
            for term in (item.id, item.title, item.detail)
        )
        grounded = set(response.evidence_ids).issubset(session.discovered_evidence)
        condition_met = any(
            token in response.reply for token in spec["expected_contains_any"]
        )
        records.append(
            {
                "id": spec["id"],
                "question_type": spec["question_type"],
                "question": spec["question"],
                "discovered_evidence": spec["discovered_evidence"],
                "expected_contains_any": spec["expected_contains_any"],
                "actual_response": response.reply,
                "provider": response.provider,
                "model": response.model,
                "mode": response.mode,
                "grounded_evidence_ids": response.evidence_ids,
                "grounded": grounded,
                "expected_condition_met": condition_met,
                "solution_leak": leaked,
                "latency_ms": elapsed_ms,
                "actual_model_status": (
                    "PASS" if response.mode == "generative" else "NOT_RUN"
                ),
            }
        )
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--provider",
        choices=("rules", "local_transformers"),
        default="rules",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    records = run(args.provider)
    rendered = json.dumps(records, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
