
from pathlib import Path
import pytest

from ai_case_file.evidence_grounding import EvidenceFactDocument
from ai_case_file.partial_evidence_answer import select_partial_facts


@pytest.fixture(scope="module")
def facts():
    path = Path("cases/grounding/ai-lab-secret.facts.json")
    document = EvidenceFactDocument.model_validate_json(
        path.read_text(encoding="utf-8")
    )
    return document.facts


@pytest.mark.parametrize("question,expected", [
    (
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        "usb-log.connected-at",
    ),
    (
        "USB 읽기 용량과 PDF 제목을 알려줘.",
        "usb-log.read-size",
    ),
    (
        "카드 인증 시각과 연구실 온도를 알려줘.",
        "access-log.authenticated-at",
    ),
])
def test_canonical_selection(question, expected, facts):
    result = select_partial_facts(
        "ai-lab-secret", question, facts
    )
    assert result is not None
    assert result.fact_ids == (expected,)


def test_hidden_fact_cannot_be_selected(facts):
    discovered_public = [
        fact for fact in facts
        if fact.evidence_id == "ev_access_log"
    ]
    result = select_partial_facts(
        "ai-lab-secret",
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        discovered_public,
    )
    assert result is None


def test_unrelated_case_is_unchanged(facts):
    result = select_partial_facts(
        "other-case",
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        facts,
    )
    assert result is None
