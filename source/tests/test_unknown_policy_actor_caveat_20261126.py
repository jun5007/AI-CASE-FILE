import pytest
from ai_case_file.unknown_evidence_policy import unsupported_detail_reply


@pytest.mark.parametrize("question", [
    "USB 연결 기록을 비교해줘. 실제 조작자는 단정하지 마.",
    "USB 감사 로그를 설명해줘. 실제 사용자는 확정하지 말아줘.",
])
def test_actor_caveat_does_not_block_known_facts(question):
    assert unsupported_detail_reply("ai-lab-secret", question) is None


@pytest.mark.parametrize("question", [
    "실제 USB를 가져간 사람의 얼굴이 기록되어 있나요?",
    "USB의 실제 조작자는 누구인지 확인해줘.",
    "USB를 훔친 사람은 누구야? 실제 조작자는 단정하지 마.",
])
def test_actual_actor_requests_remain_protected(question):
    assert unsupported_detail_reply("ai-lab-secret", question) is not None
