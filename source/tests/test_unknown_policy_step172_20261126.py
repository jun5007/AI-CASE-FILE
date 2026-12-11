import pytest
from ai_case_file.unknown_evidence_policy import unsupported_detail_reply


@pytest.mark.parametrize("question,expected", [
    ("USB를 마지막으로 만진 사람은 누구야?", True),
    ("USB 안에 무슨 PDF가 있었어?", True),
    ("연구실 내부 온도는 몇 도였어?", True),
    ("USB 저장장치에 어떤 데이터가 들어 있었어?", True),
    ("CCTV는 제외하고 USB 연결 시각만 알려줘.", False),
    ("CCTV가 없다는 건 알겠고 USB 읽기 용량은?", False),
    ("USB 파일 목록은 모른다고 하고 연결 시각을 알려줘.", False),
    ("USB 연결 시간과 CCTV 화면을 같이 알려줘.", True),
    ("USB 연결 시각 대신 CCTV 장면을 알려줘.", True),
    ("USB 감사 로그에서 읽은 데이터 크기는?", False),
    ("실제 조작자는 단정하지 말고 USB 연결 시간을 설명해줘.", False),
    ("USB 파일명 대신 읽기 용량만 알려줘.", False),
])
def test_unknown_policy_171_regression(question, expected):
    actual = unsupported_detail_reply(
        "ai-lab-secret", question
    ) is not None
    assert actual == expected
