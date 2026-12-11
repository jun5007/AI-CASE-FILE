from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .models import CaseData, Rect


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PRIVATE_CASE_DIR = PROJECT_ROOT / "cases" / "private"


class TruthTimelineStep(BaseModel):
    step: int = Field(ge=1)
    time_label: str
    time_kind: Literal["confirmed", "confirmed_range", "claimed", "unknown", "summary"]
    title: str
    image_id: str
    image_path: str | None = None
    image_crop: Rect | None = None
    image_alt: str
    description: str
    evidence_ids: list[str] = Field(default_factory=list)
    key_fact: str


class TruthTimelineDocument(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    case_id: str
    culprit_id: str
    title: str
    steps: list[TruthTimelineStep] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_step_order(self) -> "TruthTimelineDocument":
        if [item.step for item in self.steps] != list(range(1, len(self.steps) + 1)):
            raise ValueError("Truth timeline steps must be consecutive and ordered")
        if len({item.image_id for item in self.steps}) != len(self.steps):
            raise ValueError("Truth timeline image IDs must be unique")
        return self


def load_truth_timeline(case: CaseData) -> TruthTimelineDocument:
    path = PRIVATE_CASE_DIR / f"{case.id}.truth.json"
    document = TruthTimelineDocument.model_validate(
        json.loads(path.read_text(encoding="utf-8"))
    )
    if document.case_id != case.id:
        raise ValueError("Truth timeline case ID does not match")
    if document.culprit_id != case.solution.culprit_id:
        raise ValueError("Truth timeline culprit does not match the solution")
    evidence_ids = {item.id for item in case.evidence}
    for step in document.steps:
        unknown = set(step.evidence_ids) - evidence_ids
        if unknown:
            raise ValueError(f"Truth timeline references unknown evidence: {sorted(unknown)}")
        if step.image_path is not None:
            _validate_static_image(step.image_path)
    return document


def truth_timeline_payload(case: CaseData) -> dict:
    document = load_truth_timeline(case)
    evidence_by_id = {item.id: item for item in case.evidence}
    culprit = next(item for item in case.suspects if item.id == document.culprit_id)
    payload = document.model_dump()
    payload["culprit"] = {
        "id": culprit.id,
        "name": culprit.name,
        "role": culprit.role,
    }
    for step in payload["steps"]:
        step["evidence"] = [
            {"id": evidence_id, "title": evidence_by_id[evidence_id].title}
            for evidence_id in step["evidence_ids"]
        ]
        step["image_source"] = (
            "기존 CASE 001 현장 이미지의 관련 조사 영역"
            if step["image_path"] and step["image_crop"]
            else "기존 CASE 001 현장 전체 이미지"
            if step["image_path"]
            else "직접 대응하는 장면 이미지 없음 — 증거·진술 카드"
        )
    payload["source"] = "server_private_case_data"
    payload["deterministic"] = True
    return payload


def _validate_static_image(image_path: str) -> None:
    if not image_path.startswith("/static/"):
        raise ValueError("Truth timeline image must use a local static path")
    static_root = (PROJECT_ROOT / "static").resolve()
    resolved = (PROJECT_ROOT / image_path.removeprefix("/")).resolve()
    if static_root not in resolved.parents or not resolved.is_file():
        raise ValueError("Truth timeline image path is missing or outside static")
