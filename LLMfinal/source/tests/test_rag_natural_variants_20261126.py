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
            "USB 케이스가 비어 있다는 점과 USB 연결된 시점을 같이 설명해줘.",
            {"usb-case.empty", "usb-log.connected-at"},
        ),
        (
            "카드가 누구에게 배정되었고 USB 로그에는 무슨 계정이 적혀 있어?",
            {"access-log.assignment", "usb-log.account"},
        ),
        (
            "보안 봉인이 어떤 쪽으로 절단됐으며 정비표에 덧쓴 시간은?",
            {"seal.cut-direction", "maintenance.overwritten-time"},
        ),
        (
            "USB에서 읽어간 데이터 크기 및 카드 인증 시점을 정리해줘.",
            {"usb-log.read-size", "access-log.authenticated-at"},
        ),
        (
            "USB를 연결한 시간과 정비표가 덧씌워진 시각은 각각?",
            {"usb-log.connected-at", "maintenance.overwritten-time"},
        ),
    ],
)
def test_natural_language_variants(registry, question, expected):
    discovered = [e.id for e in registry.case.evidence]
    result = search_discovered_facts(
        registry, discovered, question, top_k=3
    )
    assert expected <= {f.fact_id for f in result}


def test_variants_do_not_unlock_undiscovered_evidence(registry):
    result = search_discovered_facts(
        registry,
        ["ev_usb_log"],
        "카드가 누구에게 배정되었고 USB 로그에는 무슨 계정이 적혀 있어?",
        top_k=3,
    )
    assert all(f.evidence_id == "ev_usb_log" for f in result)
