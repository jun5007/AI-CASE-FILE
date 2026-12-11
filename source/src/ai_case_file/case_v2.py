from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .models import CaseData, ReasoningRubric, Rect, Solution
from .suspect_personas import CASE001_SUSPECT_PERSONAS


class InspectableObjectType(StrEnum):
    """Server-only meaning of an inspectable object."""

    EVIDENCE = "evidence"
    ORDINARY = "ordinary"
    DECOY = "decoy"
    FABRICATED = "fabricated"
    CONDITIONAL = "conditional"


class PublicInspectableObject(BaseModel):
    id: str
    image_id: str
    hotspot: Rect
    interaction_label: str = "조사하기"


class SceneImageV2(BaseModel):
    id: str
    url: str
    alt: str
    objects: list[PublicInspectableObject]

    @model_validator(mode="after")
    def validate_object_ids(self) -> "SceneImageV2":
        object_ids = [item.id for item in self.objects]
        if len(object_ids) != len(set(object_ids)):
            raise ValueError("Inspectable object IDs must be unique per image")
        if any(item.image_id != self.id for item in self.objects):
            raise ValueError("Inspectable object image_id must match its scene image")
        return self


class LocationV2(BaseModel):
    id: str
    title: str
    public_description: str
    accessible: bool = True
    images: list[SceneImageV2]


class PublicSuspectProfileV2(BaseModel):
    id: str
    name: str
    role: str
    public_profile: str


class PublicCaseV2(BaseModel):
    schema_version: Literal["2.0"] = "2.0"
    id: str
    title: str
    subtitle: str
    briefing: str
    locations: list[LocationV2]
    suspects: list[PublicSuspectProfileV2]

    @model_validator(mode="after")
    def validate_public_ids(self) -> "PublicCaseV2":
        location_ids = [item.id for item in self.locations]
        suspect_ids = [item.id for item in self.suspects]
        if len(location_ids) != len(set(location_ids)):
            raise ValueError("Location IDs must be unique")
        if len(suspect_ids) != len(set(suspect_ids)):
            raise ValueError("Suspect IDs must be unique")
        object_ids = [
            obj.id
            for location in self.locations
            for image in location.images
            for obj in image.objects
        ]
        if len(object_ids) != len(set(object_ids)):
            raise ValueError("Inspectable object IDs must be unique in a case")
        return self


class DiscoverableEvidenceV2(BaseModel):
    id: str
    title: str
    summary: str
    detail: str
    image_observation: str


class RevealConditionV2(BaseModel):
    required_evidence_ids: list[str] = Field(default_factory=list)
    required_object_ids: list[str] = Field(default_factory=list)


class PrivateObjectRuleV2(BaseModel):
    object_id: str
    actual_type: InspectableObjectType
    evidence_id: str | None = None
    reveal_condition: RevealConditionV2 = Field(default_factory=RevealConditionV2)


class AgentKnowledgeV2(BaseModel):
    suspect_id: str
    personality: str = "legacy_not_modeled"
    speaking_style: str = "legacy_not_modeled"
    background: str = ""
    relationships: dict[str, str] = Field(default_factory=dict)
    actually_known_facts: list[str] = Field(default_factory=list)
    unknown_facts: list[str] = Field(default_factory=list)
    alibi: str = ""
    private_secrets: list[str] = Field(default_factory=list)
    behavior_goal: str = "기존 진술 범위 안에서 일관되게 응답한다."
    concealment_topics: list[str] = Field(default_factory=list)
    truth_conditions: list[str] = Field(default_factory=list)
    lie_policy: str = "legacy_scripted_statements"
    allowed_statements: dict[str, str] = Field(default_factory=dict)
    canonicality_notes: list[str] = Field(default_factory=list)


class TimelineEventV2(BaseModel):
    id: str
    occurred_at: str
    description: str
    actor_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class PrivateCaseV2(BaseModel):
    object_rules: list[PrivateObjectRuleV2]
    evidence_catalog: list[DiscoverableEvidenceV2]
    agent_knowledge: list[AgentKnowledgeV2]
    truth_timeline: list[TimelineEventV2] = Field(default_factory=list)
    solution: Solution
    reasoning_rubric: ReasoningRubric


class CaseV2Bundle(BaseModel):
    """Server container. Only ``public`` may be serialized to a case listing."""

    public: PublicCaseV2
    private: PrivateCaseV2

    @model_validator(mode="after")
    def validate_cross_references(self) -> "CaseV2Bundle":
        objects = {
            obj.id
            for location in self.public.locations
            for image in location.images
            for obj in image.objects
        }
        evidence = {item.id for item in self.private.evidence_catalog}
        suspects = {item.id for item in self.public.suspects}
        rules = {item.object_id for item in self.private.object_rules}
        if rules != objects or len(rules) != len(self.private.object_rules):
            raise ValueError("Every public object must have exactly one private rule")
        for rule in self.private.object_rules:
            if rule.evidence_id is not None and rule.evidence_id not in evidence:
                raise ValueError(f"Unknown object evidence: {rule.evidence_id}")
            unknown = set(rule.reveal_condition.required_evidence_ids) - evidence
            if unknown:
                raise ValueError(f"Unknown reveal evidence: {sorted(unknown)}")
            unknown_objects = (
                set(rule.reveal_condition.required_object_ids) - objects
            )
            if unknown_objects:
                raise ValueError(
                    f"Unknown reveal objects: {sorted(unknown_objects)}"
                )
        knowledge_ids = [item.suspect_id for item in self.private.agent_knowledge]
        if set(knowledge_ids) != suspects or len(knowledge_ids) != len(set(knowledge_ids)):
            raise ValueError("Private agent knowledge must match public suspects one-to-one")
        unknown_solution_evidence = (
            set(self.private.solution.required_evidence) - evidence
        )
        if unknown_solution_evidence:
            raise ValueError(
                f"Unknown solution evidence: {sorted(unknown_solution_evidence)}"
            )
        if self.private.solution.culprit_id not in suspects:
            raise ValueError("Solution culprit must be a public suspect")
        for event in self.private.truth_timeline:
            unknown_actors = set(event.actor_ids) - suspects
            unknown_event_evidence = set(event.evidence_ids) - evidence
            if unknown_actors or unknown_event_evidence:
                raise ValueError(f"Invalid truth timeline event: {event.id}")
        return self

    def evidence_by_id(self) -> dict[str, DiscoverableEvidenceV2]:
        return {item.id: item for item in self.private.evidence_catalog}

    def knowledge_for(self, suspect_id: str) -> AgentKnowledgeV2:
        return next(
            item for item in self.private.agent_knowledge if item.suspect_id == suspect_id
        )


def migrate_legacy_case(case: CaseData) -> CaseV2Bundle:
    """Lossless compatibility view for CASE 001 without inventing new story facts."""

    image_id = "scene-main"
    object_ids = {
        item.id: f"obj-{index:03d}"
        for index, item in enumerate(case.evidence, start=1)
    }
    objects = [
        PublicInspectableObject(
            id=object_ids[item.id], image_id=image_id, hotspot=item.hotspot
        )
        for item in case.evidence
    ]
    public = PublicCaseV2(
        id=case.id,
        title=case.title,
        subtitle=case.subtitle,
        briefing=case.briefing,
        locations=[
            LocationV2(
                id="location-main",
                title="사건 현장",
                public_description="CASE 001의 기존 단일 현장입니다.",
                images=[
                    SceneImageV2(
                        id=image_id,
                        url=case.image,
                        alt=f"{case.title} 사건 현장",
                        objects=objects,
                    )
                ],
            )
        ],
        suspects=[
            PublicSuspectProfileV2(
                id=item.id,
                name=item.name,
                role=item.role,
                public_profile=item.public_profile,
            )
            for item in case.suspects
        ],
    )
    private = PrivateCaseV2(
        object_rules=[
            PrivateObjectRuleV2(
                object_id=object_ids[item.id],
                actual_type=(
                    InspectableObjectType.CONDITIONAL
                    if item.requires
                    else InspectableObjectType.EVIDENCE
                ),
                evidence_id=item.id,
                reveal_condition=RevealConditionV2(
                    required_evidence_ids=item.requires
                ),
            )
            for item in case.evidence
        ],
        evidence_catalog=[
            DiscoverableEvidenceV2(
                id=item.id,
                title=item.title,
                summary=item.summary,
                detail=item.detail,
                image_observation=item.image_observation,
            )
            for item in case.evidence
        ],
        agent_knowledge=[
            AgentKnowledgeV2(
                suspect_id=item.id,
                background=item.public_profile,
                alibi=item.statements.get("timeline", ""),
                allowed_statements=item.statements,
                **CASE001_SUSPECT_PERSONAS.get(item.id, {}),
            )
            for item in case.suspects
        ],
        # The legacy case has no separately structured truth timeline. Leaving it
        # empty is more accurate than deriving or inventing private events.
        truth_timeline=[],
        solution=case.solution,
        reasoning_rubric=case.reasoning_rubric,
    )
    return CaseV2Bundle(public=public, private=private)


def public_case_v2_payload(bundle: CaseV2Bundle) -> dict:
    return bundle.public.model_dump()
