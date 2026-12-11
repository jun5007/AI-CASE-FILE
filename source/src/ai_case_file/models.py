from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Rect(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    def contains(self, x: float, y: float) -> bool:
        return self.x <= x <= self.x + self.width and self.y <= y <= self.y + self.height


class Evidence(BaseModel):
    id: str
    title: str
    summary: str
    detail: str
    required: bool = True
    requires: list[str] = Field(default_factory=list)
    hotspot: Rect
    image_observation: str
    detail_image: str | None = None


class Suspect(BaseModel):
    id: str
    name: str
    role: str
    public_profile: str
    statements: dict[str, str]


class Solution(BaseModel):
    culprit_id: str
    required_evidence: list[str]
    rationale: str


class ContradictionCriterion(BaseModel):
    id: str
    suspect_id: str
    evidence_id: str
    statement_key: str
    points: int = Field(gt=0)
    feedback: str


class AlternativeCriterion(BaseModel):
    suspect_id: str
    relevant_evidence_ids: list[str]
    points: int = Field(gt=0)
    feedback: str


class EvidenceRelationCriterion(BaseModel):
    id: str
    source_evidence_id: str
    target_evidence_id: str
    relation: Literal["same_asset", "precedes", "corroborates"]
    description: str


class ClaimEvidenceCriterion(BaseModel):
    id: str
    suspect_id: str
    evidence_id: str
    relation: Literal["supports", "refutes", "limits"]
    description: str


class ReasoningRubric(BaseModel):
    evidence_points: dict[str, int]
    evidence_relations: list[EvidenceRelationCriterion]
    contradiction_relations: list[ContradictionCriterion]
    claim_evidence_relations: list[ClaimEvidenceCriterion]
    alternative_reviews: list[AlternativeCriterion]
    alternative_max: int = 20
    logical_reasoning_max: int = 30

    @model_validator(mode="after")
    def validate_totals(self) -> "ReasoningRubric":
        if sum(self.evidence_points.values()) != 25:
            raise ValueError("Evidence rubric must total 25 points")
        if sum(item.points for item in self.contradiction_relations) != 25:
            raise ValueError("Contradiction rubric must total 25 points")
        if self.alternative_max != 20:
            raise ValueError("Alternative rubric must cap at 20 points")
        if sum(item.points for item in self.alternative_reviews) < self.alternative_max:
            raise ValueError("Alternative rubric must provide enough review criteria")
        if self.logical_reasoning_max != 30:
            raise ValueError("Logical reasoning rubric must reserve 30 points")
        return self


class CaseData(BaseModel):
    id: str
    title: str
    subtitle: str
    briefing: str
    image: str
    evidence: list[Evidence]
    suspects: list[Suspect]
    solution: Solution
    reasoning_rubric: ReasoningRubric

    @model_validator(mode="after")
    def validate_references(self) -> "CaseData":
        evidence_ids = {item.id for item in self.evidence}
        suspect_ids = {item.id for item in self.suspects}
        if len(evidence_ids) != len(self.evidence):
            raise ValueError("Evidence IDs must be unique")
        if len(suspect_ids) != len(self.suspects):
            raise ValueError("Suspect IDs must be unique")
        unknown_required = set(self.solution.required_evidence) - evidence_ids
        if unknown_required:
            raise ValueError(f"Unknown required evidence: {sorted(unknown_required)}")
        unknown_culprit = {self.solution.culprit_id} - suspect_ids
        if unknown_culprit:
            raise ValueError(f"Unknown culprit: {self.solution.culprit_id}")
        unknown_scored_evidence = set(self.reasoning_rubric.evidence_points) - evidence_ids
        if unknown_scored_evidence:
            raise ValueError(f"Unknown scored evidence: {sorted(unknown_scored_evidence)}")
        for relation in self.reasoning_rubric.contradiction_relations:
            if relation.suspect_id not in suspect_ids or relation.evidence_id not in evidence_ids:
                raise ValueError(f"Invalid contradiction relation: {relation.id}")
        for relation in self.reasoning_rubric.evidence_relations:
            relation_ids = {relation.source_evidence_id, relation.target_evidence_id}
            if not relation_ids.issubset(evidence_ids):
                raise ValueError(f"Invalid evidence relation: {relation.id}")
        for relation in self.reasoning_rubric.claim_evidence_relations:
            if relation.suspect_id not in suspect_ids or relation.evidence_id not in evidence_ids:
                raise ValueError(f"Invalid claim-evidence relation: {relation.id}")
        for alternative in self.reasoning_rubric.alternative_reviews:
            if alternative.suspect_id not in suspect_ids:
                raise ValueError(f"Invalid alternative suspect: {alternative.suspect_id}")
            unknown_alternative_evidence = set(alternative.relevant_evidence_ids) - evidence_ids
            if unknown_alternative_evidence:
                raise ValueError(
                    f"Unknown alternative evidence: {sorted(unknown_alternative_evidence)}"
                )
        for item in self.evidence:
            unknown_dependencies = set(item.requires) - evidence_ids
            if unknown_dependencies:
                raise ValueError(
                    f"Unknown dependencies for {item.id}: {sorted(unknown_dependencies)}"
                )
        return self


class SessionState(BaseModel):
    id: str
    case_id: str
    discovered_evidence: list[str] = Field(default_factory=list)
    chat_history: list[dict[str, str]] = Field(default_factory=list)
    visited_locations: list[str] = Field(default_factory=list)
    inspected_objects: list[str] = Field(default_factory=list)
    agent_memories: dict[str, list[dict[str, str]]] = Field(default_factory=dict)
    hint_requests: list[dict] = Field(default_factory=list)
    solved: bool = False
    attempts: int = 0
    investigation_reports: list[dict] = Field(default_factory=list)


class CreateSessionRequest(BaseModel):
    case_id: str


class InspectRequest(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    target: Literal["investigator", "mentor", "suspect"] = "mentor"
    suspect_id: str | None = None
    hint_requested: bool = False


class SolveRequest(BaseModel):
    culprit_id: str
    evidence_ids: list[str]


class ContradictionLink(BaseModel):
    suspect_id: str
    evidence_id: str


class InvestigationReportRequest(BaseModel):
    culprit_id: str
    evidence_ids: list[str] = Field(min_length=1)
    reasoning: str = Field(min_length=20, max_length=4000)
    contradiction_analysis: str = Field(min_length=20, max_length=3000)
    contradiction_links: list[ContradictionLink] = Field(default_factory=list, max_length=5)
    alternative_analysis: str = Field(min_length=20, max_length=3000)
    alternative_suspect_ids: list[str] = Field(default_factory=list, max_length=3)


class CategoryEvaluation(BaseModel):
    status: Literal["EVALUATED", "NOT_EVALUATED", "DEFERRED"]
    score: int | None
    max_score: int
    findings: list[str] = Field(default_factory=list)
    limitation: str | None = None


class ReasoningEvaluation(BaseModel):
    verified_score: int
    verified_max: int
    overall_score: int | None
    overall_max: int
    pending_points: int
    categories: dict[str, CategoryEvaluation]
    confirmed_evidence: list[dict[str, str]]
    confirmed_evidence_relations: list[dict[str, str]]
    claim_assessments: list[dict[str, str]]
    confirmed_contradictions: list[dict[str, str]]
    unsupported_claims: list[str]
    unreviewed_alternatives: list[str]
    next_steps: list[str]
    evaluator: str
    mode: str


class FeedbackEvidencePoint(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class ReasoningFeedback(BaseModel):
    core_claims: list[str]
    grounded_points: list[FeedbackEvidencePoint]
    unsupported_claims: list[str]
    fact_speculation_issues: list[str]
    alternative_questions: list[str]
    improvement_questions: list[str]
    provider: str
    model: str
    mode: Literal["rules", "generative", "fallback", "mock"]
    validation_status: Literal["VALIDATED", "FALLBACK"]
    experimental: bool = True
    logical_score: None = None
    logical_status: Literal["NOT_EVALUATED"] = "NOT_EVALUATED"
    latency_ms: int = 0
    attempted_provider: str | None = None
    attempted_model: str | None = None
    fallback_reason: str | None = None


class SolveResult(BaseModel):
    solved: bool
    verdict_revealed: bool
    culprit_correct: bool | None
    evidence_complete: bool
    citations_valid: bool
    missing_evidence: list[str]
    missing_evidence_count: int
    invalid_citations: list[str]
    message: str
    rationale: str | None = None
