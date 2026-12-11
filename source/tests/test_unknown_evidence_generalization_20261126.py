
import pytest
from ai_case_file.unknown_evidence_policy import unsupported_detail_reply


@pytest.mark.parametrize("question", [
    "감시카메라 화면에 누가 찍혔어?",
    "CCTV에는 누가 찍혔는지 보여?",
    "USB 내부에 저장된 문서 제목을 알려줘.",
    "USB의 파일 이름을 모두 알려줘.",
    "이동식 저장장치에 들어 있던 문서 목록은?",
    "실제로 USB를 훔친 사람은 누구인지 확정됐어?",
    "사건 현장의 실내 기온은 몇 도야?",
    "직원들의 휴대폰 GPS 위치를 알려줘.",
])
def test_unknown_paraphrases(question):
    assert unsupported_detail_reply("ai-lab-secret", question)


@pytest.mark.parametrize("question", [
    "USB 연결 시각을 알려줘.",
    "USB 기록에 표시된 계정은 무엇이야?",
    "봉인의 절단 방향은 무엇이야?",
    "정비표의 수정 시각은 언제야?",
    "CCTV 말고 USB 연결 시각을 알려줘.",
    "USB 파일 목록 대신 감사 로그 계정을 알려줘.",
])
def test_supported_questions_remain_available(question):
    assert unsupported_detail_reply("ai-lab-secret", question) is None


@pytest.mark.parametrize("question", [
    "USB 연결 시각과 저장된 파일 목록을 함께 알려줘.",
    "실내 온도와 USB 읽기 용량을 함께 알려줘.",
])
def test_mixed_unknown_question_is_currently_guarded(question):
    assert unsupported_detail_reply("ai-lab-secret", question)
