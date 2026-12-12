import json
from pathlib import Path
from types import SimpleNamespace

from ai_case_file.evidence_grounding import EvidenceFactRegistry
from ai_case_file.rag_adapter import search_discovered_facts


ROOT = Path(__file__).resolve().parents[1]


def registry():
    public = json.loads(
        (ROOT / "cases/ai-lab-secret.json").read_text(encoding="utf-8")
    )
    case = SimpleNamespace(
        id=public["id"],
        evidence=[
            SimpleNamespace(id=e["id"], title=e["title"])
            for e in public["evidence"]
        ],
    )
    return EvidenceFactRegistry.load(case, ROOT)


def test_access_time_first():
    results = search_discovered_facts(
        registry(),
        ["ev_access_log", "ev_usb_log"],
        "출입 카드 인증 기록은 언제 남았나요?",
    )
    assert results
    assert results[0].fact_id == "access-log.authenticated-at"


def test_comparison_retrieves_both():
    results = search_discovered_facts(
        registry(),
        ["ev_access_log", "ev_usb_log"],
        "연구실 출입과 USB 기록을 비교해 주세요.",
    )
    assert {"ev_access_log", "ev_usb_log"} <= {
        fact.evidence_id for fact in results
    }


def test_undiscovered_evidence_blocked():
    results = search_discovered_facts(
        registry(),
        ["ev_access_log"],
        "출입 기록과 USB 연결 기록을 비교해 주세요.",
        top_k=5,
    )
    assert all(f.evidence_id == "ev_access_log" for f in results)


def test_original_source_text_preserved():
    reg = registry()
    discovered = ["ev_access_log", "ev_usb_log"]
    original = {
        f.fact_id: f.source_text
        for f in reg.public_facts(discovered)
    }
    results = search_discovered_facts(
        reg, discovered, "출입과 USB 기록을 비교해 주세요."
    )
    assert results
    assert all(
        f.source_text == original[f.fact_id] for f in results
    )


def test_empty_discovery_returns_nothing():
    assert search_discovered_facts(
        registry(), [], "USB 연결 시각은 언제인가요?"
    ) == []
