from pathlib import Path

from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry
from ai_case_file.rag_adapter import search_discovered_facts


def test_f14_excludes_unrequested_connection_time():
    case = load_case("ai-lab-secret")
    registry = EvidenceFactRegistry.load(case, Path.cwd())

    found = search_discovered_facts(
        registry,
        [e.id for e in case.evidence],
        "USB 로그 계정과 정비표의 추가 기록 시각을 설명해줘.",
        top_k=3,
    )

    assert {f.fact_id for f in found} == {
        "usb-log.account",
        "maintenance.overwritten-time",
    }


def test_precision_filter_respects_discovered_evidence():
    case = load_case("ai-lab-secret")
    registry = EvidenceFactRegistry.load(case, Path.cwd())

    found = search_discovered_facts(
        registry,
        ["ev_usb_log"],
        "USB 로그 계정과 정비표의 추가 기록 시각을 설명해줘.",
        top_k=3,
    )

    assert all(f.evidence_id == "ev_usb_log" for f in found)
