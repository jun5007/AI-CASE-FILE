from pathlib import Path
import pytest
from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry
from ai_case_file.rag_adapter import search_discovered_facts

def search(question, discovered=None):
    case = load_case("ai-lab-secret")
    reg = EvidenceFactRegistry.load(case, Path.cwd())
    ids = [e.id for e in case.evidence] if discovered is None else discovered
    return search_discovered_facts(reg, ids, question)

@pytest.mark.parametrize("question,expected", [
    ("출입문에 카드를 댄 때가 언제야?", "access-log.authenticated-at"),
    ("연구실 문을 여는 데 쓴 카드의 ID는?", "access-log.card-id"),
    ("정비표에 나중에 덧쓴 시간은?", "maintenance.overwritten-time"),
    ("열쇠를 쓰지 않고 봉인을 어떻게 풀었어?", "seal.release-method"),
    ("원래 정비 종료 시각과 덧쓴 시각을 비교해줘", "maintenance.overwritten-time"),
])
def test_previously_missed_fact(question, expected):
    assert expected in [x.fact_id for x in search(question)]

@pytest.mark.parametrize("question", [
    "오늘 날씨가 어때?",
    "점심 메뉴를 추천해줘.",
    "내 휴대폰 배터리는 몇 퍼센트야?",
    "내일 주식 가격을 예측해줘.",
])
def test_unrelated_question(question):
    assert search(question) == []

def test_undiscovered_facts_remain_blocked():
    results = search("USB 연결 시각은 언제야?", ["ev_access_log"])
    assert all(x.evidence_id == "ev_access_log" for x in results)
