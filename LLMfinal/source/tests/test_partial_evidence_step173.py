
from types import SimpleNamespace

import pytest

from ai_case_file.partial_evidence_answer import (
    select_partial_facts,
)


FACTS = [
    SimpleNamespace(fact_id="usb-log.connected-at"),
    SimpleNamespace(fact_id="usb-log.account"),
    SimpleNamespace(fact_id="usb-log.read-size"),
    SimpleNamespace(fact_id="access-log.authenticated-at"),
]


@pytest.mark.parametrize("question,expected", [
    (
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        "usb-log.connected-at",
    ),
    (
        "CCTV 화면과 USB 연결 시각을 알려줘.",
        "usb-log.connected-at",
    ),
    (
        "USB 연결 시간과 CCTV 장면을 같이 알려줘.",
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
def test_supported_mixed_question(question, expected):
    result = select_partial_facts(
        "ai-lab-secret", question, FACTS
    )
    assert result is not None
    assert result.fact_ids == (expected,)
    assert result.unsupported_topic


@pytest.mark.parametrize("question", [
    "CCTV 장면을 알려줘.",
    "USB 연결 시각을 알려줘.",
    "CCTV는 제외하고 USB 연결 시각만 알려줘.",
    "USB 연결 시각 대신 CCTV 장면을 알려줘.",
    "USB 파일 목록은 말하지 말고 읽기 용량만 알려줘.",
])
def test_no_partial_selection(question):
    assert select_partial_facts(
        "ai-lab-secret", question, FACTS
    ) is None


def test_undiscovered_facts_not_selected():
    assert select_partial_facts(
        "ai-lab-secret",
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        [],
    ) is None


def test_other_case_unaffected():
    assert select_partial_facts(
        "other-case",
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        FACTS,
    ) is None


def test_unrelated_fact_not_selected():
    result = select_partial_facts(
        "ai-lab-secret",
        "USB 연결 시각과 CCTV 화면을 알려줘.",
        [FACTS[1]],
    )
    assert result is None
