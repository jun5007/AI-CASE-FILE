from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai_case_file.stage013b_experiment import (
    merge_after_human_review,
    run_experiment_step,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run one separately approved Stage 013-B Gemini VLM step."
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--approved-external-data", action="store_true")
    parser.add_argument("--confirmed-free-tier", action="store_true")
    parser.add_argument("--confirmed-no-billing", action="store_true")
    parser.add_argument("--accepted-free-service-review-terms", action="store_true")
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--confirm-previous-human-review-pass", action="store_true")
    parser.add_argument("--finalize-reviewed-result", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    previous = None
    case_index = 0
    if args.resume_from:
        previous = json.loads(args.resume_from.read_text(encoding="utf-8"))
        if not args.confirm_previous_human_review_pass:
            raise RuntimeError("resuming requires an explicit PASS for the previous human review")
        reviewed = merge_after_human_review(previous)
        if args.finalize_reviewed_result:
            result = reviewed
        else:
            if reviewed["status"] == "COMPLETED":
                raise RuntimeError("all Stage 013-B cases are already complete")
            case_index = len(reviewed["results"])
            current = run_experiment_step(
                case_index=case_index,
                execute=args.execute,
                approved_external_data=args.approved_external_data,
                confirmed_free_tier=args.confirmed_free_tier,
                confirmed_no_billing=args.confirmed_no_billing,
                accepted_free_service_review_terms=args.accepted_free_service_review_terms,
            )
            result = merge_after_human_review(previous, current)
    else:
        if args.finalize_reviewed_result:
            raise RuntimeError("finalize requires --resume-from")
        result = run_experiment_step(
            case_index=case_index,
            execute=args.execute,
            approved_external_data=args.approved_external_data,
            confirmed_free_tier=args.confirmed_free_tier,
            confirmed_no_billing=args.confirmed_no_billing,
            accepted_free_service_review_terms=args.accepted_free_service_review_terms,
        )

    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
