import pytest

from ai_case_file.unknown_evidence_policy import unsupported_detail_reply


@pytest.mark.parametrize("question", [
    "실제 USB를 가져간 사람의 얼굴이 기록되어 있나요?",
    "연구실 CCTV 영상의 정확한 촬영 장면을 설명해줘.",
    "USB 안에 들어 있던 파일의 전체 목록은 무엇이야?",
    "USB를 마지막으로 손에 쥔 사람을 확정할 수 있어?",
    "연구실의 모든 직원 휴대전화 위치 기록은?",
    "실제로 누가 봉인을 해제했는지 확실하게 증명됐어?",
    "YS-04 카드의 실제 사용자를 객관적으로 확정할 수 있어?",
    "USB 읽기 작업이 어떤 파일을 대상으로 했는지 알려줘.",
    "오늘 연구실의 정확한 실내 온도는?",
    "사건 당일 목격자의 영상 증언 전문을 보여줘.",
])
def test_unknown_detail_is_not_invented(question):
    reply = unsupported_detail_reply("ai-lab-secret", question)
    assert reply is not None
    assert "확인할 수 없습니다" in reply


@pytest.mark.parametrize("question", [
    "USB 연결 시각과 출입 인증 시각을 알려줘.",
    "USB 로그 계정과 정비표의 추가 기록 시각을 설명해줘.",
    "봉인의 절단 방향과 해제 방법은?",
    "안녕, 한별아",
])
def test_known_questions_remain_on_normal_route(question):
    assert unsupported_detail_reply("ai-lab-secret", question) is None


def test_policy_is_not_applied_to_other_cases():
    assert unsupported_detail_reply(
        "other-case", "CCTV 영상을 설명해줘."
    ) is None
