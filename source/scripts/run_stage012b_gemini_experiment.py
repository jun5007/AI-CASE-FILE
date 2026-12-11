from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai_case_file.stage012b_experiment import merge_experiment_results, run_experiment


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the separately approved Stage 012-B independent Judge experiment."
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--approved-external-data", action="store_true")
    parser.add_argument("--confirmed-free-tier", action="store_true")
    parser.add_argument("--confirmed-no-billing", action="store_true")
    parser.add_argument("--accepted-free-service-review-terms", action="store_true")
    parser.add_argument("--case-limit", type=int)
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    previous = None
    start_index = 0
    if args.resume_from:
        previous = json.loads(args.resume_from.read_text(encoding="utf-8"))
        if previous.get("status") != "PARTIAL":
            raise RuntimeError("resume requires a successful PARTIAL result")
        start_index = len(previous.get("results", []))
    result = run_experiment(
        execute=args.execute,
        approved_external_data=args.approved_external_data,
        confirmed_free_tier=args.confirmed_free_tier,
        confirmed_no_billing=args.confirmed_no_billing,
        accepted_free_service_review_terms=args.accepted_free_service_review_terms,
        start_index=start_index,
        case_limit=args.case_limit,
    )
    if previous is not None:
        result = merge_experiment_results(previous, result)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()

