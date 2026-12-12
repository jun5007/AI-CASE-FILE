from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai_case_file.stage011f_experiment import run_experiment


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the separately approved Stage 011-F hybrid grounding experiment."
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--approved-external-data", action="store_true")
    parser.add_argument("--confirmed-free-tier", action="store_true")
    parser.add_argument("--confirmed-no-billing", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_experiment(
        execute=args.execute,
        approved_external_data=args.approved_external_data,
        confirmed_free_tier=args.confirmed_free_tier,
        confirmed_no_billing=args.confirmed_no_billing,
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()

