from pathlib import Path

import pytest

from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry
from ai_case_file.rag_adapter import search_discovered_facts


@pytest.fixture
def registry():
    case = load_case("ai-lab-secret")
    return EvidenceFactRegistry.load(case, Path.cwd())


@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "USB 저장 케이스에 장치가 남아 있었는지와 USB 연결 시점을 알려줘.",
            {"usb-case.empty", "usb-log.connected-at"},
        ),
        (
            "출입카드의 배정 대상과 USB 감사기록의 사용자 계정은?",
            {"access-log.assignment", "usb-log.account"},
        ),
        (
            "USB가 연결된 시간과 보관 케이스의 상태를 알려줘.",
            {"usb-case.empty", "usb-log.connected-at"},
        ),
        (
            "USB 로그 계정과 정비표의 추가 기록 시각을 설명해줘.",
            {"usb-log.account", "maintenance.overwritten-time"},
        ),
        (
            "출입 인증 시각 및 USB에서 읽은 데이터 용량은?",
            {"access-log.authenticated-at", "usb-log.read-size"},
        ),
    ],
)
def test_fresh20_failed_questions_retrieve_all_facts(
    registry, question, expected
):
    discovered = [e.id for e in registry.case.evidence]
    results = search_discovered_facts(
        registry, discovered, question, top_k=3
    )
    assert expected <= {fact.fact_id for fact in results}


def test_new_alias_does_not_unlock_undiscovered_evidence(registry):
    results = search_discovered_facts(
        registry,
        ["ev_access_log"],
        "출입카드의 배정 대상과 USB 감사기록의 사용자 계정은?",
        top_k=3,
    )
    assert all(
        fact.evidence_id == "ev_access_log"
        for fact in results
    )
