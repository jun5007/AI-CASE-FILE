from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .models import CaseData


FactValueType = Literal["time", "string", "number", "identifier", "boolean"]
TimePrecision = Literal["hour", "minute", "second"]
FactSourceKind = Literal["objective_record", "physical_observation", "statement"]


class EvidenceFact(BaseModel):
    fact_id: str
    evidence_id: str
    subject: str
    predicate: str
    value: str | int | float | bool
    value_type: FactValueType
    time_precision: TimePrecision | None = None
    source_text: str = Field(min_length=1)
    source_kind: FactSourceKind

    @model_validator(mode="after")
    def validate_time_contract(self) -> "EvidenceFact":
        if self.value_type == "time":
            if not isinstance(self.value, str) or self.time_precision is None:
                raise ValueError("time facts require a string value and precision")
            parse_canonical_time(self.value, self.time_precision)
        elif self.time_precision is not None:
            raise ValueError("non-time facts cannot declare time precision")
        return self


class EvidenceFactDocument(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    case_id: str
    facts: list[EvidenceFact]

    @model_validator(mode="after")
    def validate_fact_ids(self) -> "EvidenceFactDocument":
        ids = [item.fact_id for item in self.facts]
        if len(ids) != len(set(ids)):
            raise ValueError("fact IDs must be unique within a case")
        return self


@dataclass(frozen=True)
class NormalizedTime:
    hour: int
    minute: int
    second: int | None
    precision: TimePrecision


_COLON_TIME = re.compile(
    r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?(?!\d)"
)
_KOREAN_TIME = re.compile(
    r"(?:(오전|오후)\s*)?(\d{1,2})\s*시"
    r"(?:\s*(\d{1,2})\s*분)?(?:\s*(\d{1,2})\s*초)?"
)
_TITLE_TOKEN = re.compile(r"[0-9A-Za-z가-힣]+")
_GENERIC_TITLE_WORDS = frozenset({"기록", "확인", "사실", "설명", "증거"})


def parse_canonical_time(value: str, precision: TimePrecision) -> NormalizedTime:
    match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?", value)
    if not match:
        raise ValueError(f"invalid canonical time: {value}")
    second = int(match.group(3)) if match.group(3) is not None else None
    if precision == "second" and second is None:
        raise ValueError("second-precision time requires seconds")
    if precision != "second" and second is not None:
        raise ValueError("minute/hour precision cannot include seconds")
    return NormalizedTime(int(match.group(1)), int(match.group(2)), second, precision)


def extract_normalized_times(text: str) -> list[NormalizedTime]:
    found: list[tuple[int, NormalizedTime]] = []
    occupied: list[tuple[int, int]] = []
    for match in _COLON_TIME.finditer(text):
        second = int(match.group(3)) if match.group(3) is not None else None
        found.append(
            (
                match.start(),
                NormalizedTime(
                    int(match.group(1)),
                    int(match.group(2)),
                    second,
                    "second" if second is not None else "minute",
                ),
            )
        )
        occupied.append(match.span())
    for match in _KOREAN_TIME.finditer(text):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        meridiem, hour_text, minute_text, second_text = match.groups()
        hour = int(hour_text)
        if meridiem:
            if not 1 <= hour <= 12:
                continue
            if meridiem == "오전":
                hour = 0 if hour == 12 else hour
            else:
                hour = 12 if hour == 12 else hour + 12
        if hour > 23:
            continue
        minute = int(minute_text or 0)
        second = int(second_text) if second_text is not None else None
        if minute > 59 or (second is not None and second > 59):
            continue
        precision: TimePrecision = (
            "second" if second is not None else "minute" if minute_text else "hour"
        )
        found.append((match.start(), NormalizedTime(hour, minute, second, precision)))
    return [item for _, item in sorted(found, key=lambda item: item[0])]


def times_compatible(mention: NormalizedTime, allowed: NormalizedTime) -> bool:
    if mention.hour != allowed.hour:
        return False
    if mention.precision == "hour":
        return True
    if mention.minute != allowed.minute:
        return False
    if mention.precision == "second":
        return allowed.second is not None and mention.second == allowed.second
    return True


class EvidenceFactRegistry:
    """Server-owned facts. Selection never changes evidence or verdict state."""

    def __init__(self, document: EvidenceFactDocument, case: CaseData) -> None:
        if document.case_id != case.id:
            raise ValueError("fact registry case does not match case data")
        evidence_ids = {item.id for item in case.evidence}
        unknown = {item.evidence_id for item in document.facts} - evidence_ids
        if unknown:
            raise ValueError(f"fact registry has unknown evidence: {sorted(unknown)}")
        self.document = document
        self.case = case
        self._by_id = {item.fact_id: item for item in document.facts}
        self._evidence_titles = {item.id: item.title for item in case.evidence}

    @classmethod
    def load(cls, case: CaseData, project_root: Path) -> "EvidenceFactRegistry":
        path = project_root / "cases" / "grounding" / f"{case.id}.facts.json"
        document = EvidenceFactDocument.model_validate_json(
            path.read_text(encoding="utf-8")
        )
        return cls(document, case)

    def public_facts(self, discovered_evidence: list[str]) -> list[EvidenceFact]:
        allowed = set(discovered_evidence)
        return [item for item in self.document.facts if item.evidence_id in allowed]

    def validate_selection(
        self, fact_ids: list[str], discovered_evidence: list[str]
    ) -> list[EvidenceFact]:
        if len(fact_ids) != len(set(fact_ids)):
            raise ValueError("detective response selected duplicate fact IDs")
        unknown = set(fact_ids) - set(self._by_id)
        if unknown:
            raise ValueError("detective response selected unknown fact IDs")
        discovered = set(discovered_evidence)
        selected = [self._by_id[item] for item in fact_ids]
        if any(item.evidence_id not in discovered for item in selected):
            raise ValueError("detective response selected facts from undiscovered evidence")
        return selected

    def relevant_evidence_ids(
        self, question: str, discovered_evidence: list[str]
    ) -> set[str]:
        normalized = question.casefold()
        matches: set[str] = set()

        # Explicit aliases for discovered evidence.
        # These aliases improve multi-evidence question validation.
        # They never grant access to undiscovered evidence.
        evidence_aliases = {
            "ev_usb_case": (
                "usb 케이스", "보관 케이스", "케이스",
            ),
            "ev_usb_log": (
                "usb 연결", "usb 로그", "연결 로그", "연결 시각",
                "usb 읽기", "읽기 작업 용량", "읽기 용량",
                "usb에서 읽", "usb를 읽", "읽어간 데이터",
                "usb를 연결", "usb에 연결", "usb 감사", "usb 감사기록",
            ),
            "ev_access_log": (
                "출입", "출입카드", "출입 카드",
                "카드 배정", "카드 번호", "배정자", "인증 카드",
                "카드 인증", "카드 사용", "인증 시간",
                "배정되", "누구에게 배정",
            ),
            "ev_maintenance_note": (
                "정비", "정비표", "정비 일정", "덧쓴 시각",
            ),
            "ev_broken_seal": (
                "봉인", "봉인 슬롯",
            ),
        }

        for evidence_id in discovered_evidence:
            title = self._evidence_titles.get(evidence_id, "")
            tokens = {
                item.casefold()
                for item in _TITLE_TOKEN.findall(title)
                if len(item) >= 2 and item not in _GENERIC_TITLE_WORDS
            }
            audit_log_alias = (
                evidence_id == "ev_usb_log"
                and "usb" in title.casefold()
                and "연결" in title
                and "시스템 감사 로그" in normalized
            )
            if (
                title.casefold() in normalized
                or sum(token in normalized for token in tokens) >= 2
                or audit_log_alias
                or any(
                    alias in normalized
                    for alias in evidence_aliases.get(evidence_id, ())
                )
            ):
                matches.add(evidence_id)
        return matches or set(discovered_evidence)

    def validate_time_mentions(
        self, text: str, allowed_fact_ids: list[str]
    ) -> None:
        mentions = extract_normalized_times(text)
        if not mentions:
            return
        selected = [self._by_id[item] for item in allowed_fact_ids if item in self._by_id]
        allowed_times = [
            parse_canonical_time(str(item.value), item.time_precision)
            for item in selected
            if item.value_type == "time" and item.time_precision is not None
        ]
        if any(
            not any(times_compatible(mention, allowed) for allowed in allowed_times)
            for mention in mentions
        ):
            raise ValueError("detective response invented or misattributed a time")

    def validate_subject_action_claims(
        self, text: str, selected_facts: list[EvidenceFact]
    ) -> None:
        """Reject unsupported assertions that a named suspect performed an action."""
        normalized = text.casefold()
        selected_corpus = " ".join(
            f"{item.subject} {item.value} {item.source_text}"
            for item in selected_facts
        ).casefold()
        action_terms = ("직접", "열었다", "사용했다", "연결했다", "가져갔다", "유출했다")
        has_action_assertion = any(term in normalized for term in action_terms)
        if not has_action_assertion:
            return
        for sentence in re.split(r"[.!?\n]+", normalized):
            sentence = sentence.strip()
            if not sentence or not any(
                term in sentence for term in action_terms
            ):
                continue

            for suspect in self.case.suspects:
                name = suspect.name.casefold()
                if name not in sentence:
                    continue

                # Allow only an explicit, non-assertive uncertainty statement.
                uncertainty = re.search(
                    rf"{re.escape(name)}(?:이|가)\s+[^.!?\n]{{1,80}}?"
                    r"(?:했다고|했는지)\s+(?:단정|확정)할 수 없"
                    r"(?:습니다|어요|다)\s*$",
                    sentence,
                )

                # An established-action assertion cannot be disguised
                # by adding an uncertainty phrase afterward.
                assertion_markers = (
                    "연결했습니다",
                    "사용했습니다",
                    "열었습니다",
                    "가져갔습니다",
                    "유출했습니다",
                    "확인됐",
                    "확인되었",
                    "입증",
                    "명백",
                )

                if uncertainty and not any(
                    marker in sentence for marker in assertion_markers
                ):
                    continue

                if name not in selected_corpus:
                    raise ValueError(
                        "detective response asserted an unsupported subject relation"
                    )
                raise ValueError(
                    "detective response asserted an unsupported subject-action relation"
                )

    def evidence_ids_for(self, facts: list[EvidenceFact]) -> list[str]:
        return list(dict.fromkeys(item.evidence_id for item in facts))

    def render_verified_answer(self, facts: list[EvidenceFact]) -> str:
        source_texts = list(dict.fromkeys(item.source_text for item in facts))
        return "확인된 기록을 그대로 정리하면, " + " ".join(source_texts)


def public_fact_payload(facts: list[EvidenceFact]) -> list[dict[str, object]]:
    return [
        {
            "fact_id": item.fact_id,
            "evidence_id": item.evidence_id,
            "subject": item.subject,
            "predicate": item.predicate,
            "value": item.value,
            "value_type": item.value_type,
            "time_precision": item.time_precision,
            "source_text": item.source_text,
            "source_kind": item.source_kind,
        }
        for item in facts
    ]

