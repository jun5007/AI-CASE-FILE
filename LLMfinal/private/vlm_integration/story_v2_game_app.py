from __future__ import annotations

import json
import hashlib
from pathlib import Path
from functools import lru_cache

from final_suspect_game_app import (
    app,
    game,
    suspect_service,
    safe_transport,
    v2_transport,
)

import final_integrated_game_app as integration

from ai_case_file import repository

from ai_case_file.models import CaseData

from ai_case_file.case_v2 import (
    migrate_legacy_case,
)

from ai_case_file.truth_timeline import (
    load_truth_timeline,
)

from evidence_grounding_v2 import (
    EvidenceGroundedPromptBuilder,
)


ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent

CASE_ID = "ai-lab-secret"

STORY_RUN = Path(
    (BASE / "case_story_v2_run.txt")
    .read_text().strip()
).resolve()

assert STORY_RUN.is_relative_to(BASE)

manifest = json.loads(
    (STORY_RUN / "manifest.json")
    .read_text()
)

original_path = (
    ROOT / "source/cases/ai-lab-secret.json"
)

assert hashlib.sha256(
    original_path.read_bytes()
).hexdigest() == manifest["source_sha256"]

candidate = json.loads(
    (STORY_RUN / "ai-lab-secret.candidate.json")
    .read_text(encoding="utf-8")
)

relationships = json.loads(
    (STORY_RUN / "suspect_relationships.json")
    .read_text(encoding="utf-8")
)

assert candidate["id"] == CASE_ID
assert relationships["case_id"] == CASE_ID
assert relationships["verified_evidence"] is False
assert relationships["can_affect_verdict"] is False

original_loader = repository.load_case
original_v2_loader = repository.load_case_v2

original_case = original_loader(CASE_ID)

# Preserve the original private solution and rubric.

revised_case = CaseData.model_validate({
    **candidate,
    "solution": original_case.solution.model_dump(),
    "reasoning_rubric": (
        original_case.reasoning_rubric.model_dump()
    ),
})

assert revised_case.solution == original_case.solution

assert (
    revised_case.reasoning_rubric
    == original_case.reasoning_rubric
)

assert load_truth_timeline(
    revised_case
) == load_truth_timeline(
    original_case
)

for old, new in zip(
    original_case.evidence,
    revised_case.evidence,
):
    for field in (
        "id",
        "required",
        "requires",
        "hotspot",
        "detail_image",
        "image_observation",
    ):
        assert getattr(old, field) == getattr(new, field)

revised_bundle = migrate_legacy_case(
    revised_case
)

assert (
    revised_bundle.private.solution
    == original_case.solution
)

assert (
    revised_bundle.private.reasoning_rubric
    == original_case.reasoning_rubric
)


@lru_cache(maxsize=32)
def story_load_case(case_id):

    if case_id == CASE_ID:
        return revised_case

    return original_loader(case_id)


@lru_cache(maxsize=32)
def story_load_case_v2(case_id):

    if case_id == CASE_ID:
        return revised_bundle

    return original_v2_loader(case_id)


def story_list_cases():

    return [
        story_load_case(path.stem)
        for path in sorted(
            repository.CASES_DIR.glob("*.json")
        )
    ]


# These assignments affect this Python process only.

repository.load_case = story_load_case
repository.load_case_v2 = story_load_case_v2
repository.list_cases = story_list_cases

game.load_case = story_load_case
game.load_case_v2 = story_load_case_v2
game.list_cases = story_list_cases


class StoryPersonaPromptBuilder(
    EvidenceGroundedPromptBuilder
):

    def build(self, invocation):

        messages = super().build(invocation)

        if invocation.case_id != CASE_ID:
            return messages

        payload = json.loads(
            messages[0]["content"]
        )

        profile = relationships["suspects"][
            invocation.agent_id
        ]

        private_state = payload[
            "private_role_state"
        ]

        # Replace old relationship information
        # with the new role-specific context.

        private_state["relationships"] = (
            profile["relationships"]
        )

        private_state["behavior_goal"] = (
            profile["interrogation_goal"]
        )

        payload["character_relationship_context"] = {
            "relationships": profile["relationships"],
            "personal_relationship_known": False,
            "authority": "character_context_only",
            "verified_evidence": False,
        }

        payload["rules"].extend([
            "인물 관계는 업무상 관계로 설명한다.",
            "개인적인 친분이나 갈등은 확인되지 않았다.",
            "확인되지 않은 사적 관계를 만들지 않는다.",
            "업무상 관계가 있으면서 관계가 전혀 없다고 모순되게 답하지 않는다.",
            "업무 관계만으로 사건 가담 여부를 판단하지 않는다.",
            "기존 진술과 발견한 증거를 구분한다.",
        ])

        payload["rules"] = list(
            dict.fromkeys(payload["rules"])
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages


suspect_service.prompt_builder = (
    StoryPersonaPromptBuilder(
        game,
        integration.adaptive_rag,
        integration.visual_retriever,
    )
)

game.suspect_dialogue = suspect_service


@app.get("/api/story-v2-status")
def story_v2_status():

    return {
        "story_version": "2.0",
        "relationship_profiles": 3,
        "original_solution_preserved": True,
        "original_rubric_preserved": True,
        "original_truth_timeline_preserved": True,
        "evidence_count": 5,
        "relationship_authority": "character_context_only",
        "model": safe_transport.public_status(),
    }
