from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .models import CaseData
from .case_v2 import CaseV2Bundle, migrate_legacy_case


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = PROJECT_ROOT / "cases"
PRIVATE_CASES_DIR = CASES_DIR / "private"


@lru_cache(maxsize=32)
def load_case(case_id: str) -> CaseData:
    path = CASES_DIR / f"{case_id}.json"
    solution_path = PRIVATE_CASES_DIR / f"{case_id}.solution.json"
    evaluation_path = PRIVATE_CASES_DIR / f"{case_id}.evaluation.json"
    if not path.is_file():
        raise KeyError(case_id)
    if not solution_path.is_file():
        raise RuntimeError(f"Server-only solution is missing for case: {case_id}")
    if not evaluation_path.is_file():
        raise RuntimeError(f"Server-only evaluation rubric is missing for case: {case_id}")
    public_data = json.loads(path.read_text(encoding="utf-8"))
    solution_data = json.loads(solution_path.read_text(encoding="utf-8"))
    evaluation_data = json.loads(evaluation_path.read_text(encoding="utf-8"))
    return CaseData.model_validate(
        {
            **public_data,
            "solution": solution_data,
            "reasoning_rubric": evaluation_data,
        }
    )


def list_cases() -> list[CaseData]:
    return [load_case(path.stem) for path in sorted(CASES_DIR.glob("*.json"))]


@lru_cache(maxsize=32)
def load_case_v2(case_id: str) -> CaseV2Bundle:
    """Compatibility adapter until native v2 case files are introduced."""
    return migrate_legacy_case(load_case(case_id))
