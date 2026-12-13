from __future__ import annotations

import json
import hashlib

from pathlib import Path
from functools import lru_cache

from final_submission_game_app import (
    app,
    game,
    submission_status,
)

import story_v2_game_app as story

from ai_case_file import repository
from ai_case_file import truth_timeline as timeline_module

from ai_case_file.models import CaseData
from ai_case_file.case_v2 import migrate_legacy_case


ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent

CASE_ID = "ai-lab-secret"

EXPLANATION_RUN = Path(
    (BASE / "case_explanation_v3_run.txt")
    .read_text().strip()
).resolve()

assert EXPLANATION_RUN.is_relative_to(BASE)

manifest = json.loads(
    (EXPLANATION_RUN / "summary.json")
    .read_text(encoding="utf-8")
)

assert manifest["passed"] == manifest["total"]
assert manifest["culprit_changed"] is False
assert manifest["scoring_changed"] is False

private_dir = ROOT / "source/cases/private"

for name, expected_hash in (
    manifest["original_hashes"].items()
):

    path = (
        private_dir
        / f"ai-lab-secret.{name}.json"
    )

    assert hashlib.sha256(
        path.read_bytes()
    ).hexdigest() == expected_hash


def read_candidate(name):

    return json.loads(
        (
            EXPLANATION_RUN
            / f"ai-lab-secret.{name}.json"
        ).read_text(encoding="utf-8")
    )


original_case = story.revised_case

old_case_loader = repository.load_case
old_v2_loader = repository.load_case_v2

old_truth_loader = (
    timeline_module.load_truth_timeline
)

guarded_truth_payload = (
    game.truth_timeline_payload
)

payload = original_case.model_dump()

payload["solution"] = read_candidate("solution")
payload["reasoning_rubric"] = (
    read_candidate("evaluation")
)

final_case = CaseData.model_validate(payload)

final_bundle = migrate_legacy_case(
    final_case
)

assert (
    final_case.solution.culprit_id
    == original_case.solution.culprit_id
)

assert (
    final_case.solution.required_evidence
    == original_case.solution.required_evidence
)

assert (
    final_case.evidence
    == original_case.evidence
)

assert (
    final_case.suspects
    == original_case.suspects
)

assert (
    final_case.reasoning_rubric.evidence_points
    == original_case.reasoning_rubric.evidence_points
)

assert (
    final_bundle.private.solution
    == final_case.solution
)

assert (
    final_bundle.private.reasoning_rubric
    == final_case.reasoning_rubric
)

assert (
    final_case.solution.rationale
    != original_case.solution.rationale
)

# Validate the revised timeline with the
# existing timeline model.

original_timeline = old_truth_loader(
    original_case
)

final_timeline = type(
    original_timeline
).model_validate(
    read_candidate("truth")
)

assert final_timeline.case_id == CASE_ID

assert (
    final_timeline.culprit_id
    == final_case.solution.culprit_id
)

assert (
    len(final_timeline.steps)
    == len(original_timeline.steps)
)

for old, new in zip(
    original_timeline.steps,
    final_timeline.steps,
):

    assert old.step == new.step

    assert (
        old.evidence_ids
        == new.evidence_ids
    )

    assert (
        old.image_path
        == new.image_path
    )

    assert (
        old.image_crop
        == new.image_crop
    )


@lru_cache(maxsize=32)
def final_load_case(case_id):

    if case_id == CASE_ID:
        return final_case

    return old_case_loader(case_id)


@lru_cache(maxsize=32)
def final_load_case_v2(case_id):

    if case_id == CASE_ID:
        return final_bundle

    return old_v2_loader(case_id)


def final_list_cases():

    return [
        final_load_case(path.stem)
        for path in sorted(
            repository.CASES_DIR.glob("*.json")
        )
    ]


def final_load_truth_timeline(case):

    if case.id == CASE_ID:

        return final_timeline.model_copy(
            deep=True
        )

    return old_truth_loader(case)


# Replace only process-local references.

repository.load_case = final_load_case
repository.load_case_v2 = final_load_case_v2
repository.list_cases = final_list_cases

game.load_case = final_load_case
game.load_case_v2 = final_load_case_v2
game.list_cases = final_list_cases

timeline_module.load_truth_timeline = (
    final_load_truth_timeline
)

# The original security wrapper must remain.

assert (
    game.truth_timeline_payload
    is guarded_truth_payload
)

# Without an authorized final verdict,
# the guarded function must return nothing.

assert game.truth_timeline_payload(
    final_case
) is None


@app.get("/api/final-explanation-status")
def final_explanation_status():

    return {
        "story_version": "2.0",
        "explanation_version": "3.0",
        "original_case_files_preserved": True,
        "culprit_preserved": True,
        "required_evidence_preserved": True,
        "scoring_preserved": True,
        "truth_security_preserved": True,
        "verified_score_max": 70,
        "logical_reasoning_score": None,
        "logical_reasoning_status": "NOT_EVALUATED",
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "submission_policy": submission_status,
    }
