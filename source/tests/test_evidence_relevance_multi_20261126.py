from pathlib import Path

import pytest

from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry


@pytest.fixture
def registry():
    case = load_case("ai-lab-secret")
    return EvidenceFactRegistry.load(case, Path.cwd())


@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "USB 케이스 자산 번호와 봉인 슬롯 번호의 관계를 설명해줘.",
            {"ev_usb_case", "ev_broken_seal"},
        ),
        (
            "USB 연결 시각과 출입 인증 시각을 함께 알려줘.",
            {"ev_usb_log", "ev_access_log"},
        ),
        (
            "정비표의 추가 시각과 USB 연결 시각을 알려줘.",
            {"ev_maintenance_note", "ev_usb_log"},
        ),
        (
            "봉인 해제 방식과 정비표에 덧쓴 시각을 정리해줘.",
            {"ev_broken_seal", "ev_maintenance_note"},
        ),
        (
            "USB 연결 로그의 계정과 출입카드 배정자를 알려줘.",
            {"ev_usb_log", "ev_access_log"},
        ),
    ],
)
def test_multi_evidence_aliases(registry, question, expected):
    discovered = [e.id for e in registry.case.evidence]
    result = registry.relevant_evidence_ids(
        question, discovered
    )
    assert result == expected


def test_undiscovered_evidence_stays_blocked(registry):
    result = registry.relevant_evidence_ids(
        "USB 연결 시각과 출입 인증 시각을 알려줘.",
        ["ev_usb_log"],
    )
    assert result == {"ev_usb_log"}


def test_usb_read_size_and_access_time_both_relevant(registry):
    discovered = [e.id for e in registry.case.evidence]
    result = registry.relevant_evidence_ids(
        "출입 인증 시간과 USB 읽기 작업 용량을 알려줘.",
        discovered,
    )
    assert result == {"ev_access_log", "ev_usb_log"}


def test_usb_read_alias_cannot_access_undiscovered_log(registry):
    result = registry.relevant_evidence_ids(
        "출입 인증 시간과 USB 읽기 작업 용량을 알려줘.",
        ["ev_access_log"],
    )
    assert result == {"ev_access_log"}


def test_card_auth_and_usb_connection_both_relevant(registry):
    discovered = [e.id for e in registry.case.evidence]
    result = registry.relevant_evidence_ids(
        "USB의 연결 시간과 카드 인증 시간은 언제야?",
        discovered,
    )
    assert result == {"ev_usb_log", "ev_access_log"}


def test_card_auth_alias_does_not_unlock_evidence(registry):
    result = registry.relevant_evidence_ids(
        "USB의 연결 시간과 카드 인증 시간은 언제야?",
        ["ev_usb_log"],
    )
    assert result == {"ev_usb_log"}


def test_seal_opening_and_case_state_both_relevant(registry):
    discovered = [e.id for e in registry.case.evidence]
    result = registry.relevant_evidence_ids(
        "보관 케이스가 비어 있었는지와 봉인을 어떤 방식으로 열었는지 알려줘.",
        discovered,
    )
    assert result == {"ev_usb_case", "ev_broken_seal"}
