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
            "USB의 연결 시간과 카드 인증 시간은 언제야?",
            {"usb-log.connected-at", "access-log.authenticated-at"},
        ),
        (
            "보관 케이스가 비어 있었는지와 봉인을 어떤 방식으로 열었는지 알려줘.",
            {"usb-case.empty", "seal.release-method"},
        ),
        (
            "출입 인증 시간과 USB 읽기 작업 용량을 알려줘.",
            {"access-log.authenticated-at", "usb-log.read-size"},
        ),
        (
            "봉인 절단 방향 및 USB 연결 계정을 알려줘.",
            {"seal.cut-direction", "usb-log.account"},
        ),
    ],
)
def test_multi_fact_retrieval(registry, question, expected):
    discovered = [e.id for e in registry.case.evidence]
    result = search_discovered_facts(
        registry, discovered, question, top_k=3
    )
    assert expected <= {fact.fact_id for fact in result}


def test_undiscovered_evidence_is_not_retrieved(registry):
    result = search_discovered_facts(
        registry,
        ["ev_usb_case"],
        "USB 케이스가 비었는지와 봉인을 어떻게 열었는지 알려줘.",
        top_k=3,
    )
    assert all(
        fact.evidence_id == "ev_usb_case"
        for fact in result
    )
