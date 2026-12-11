from ai_case_file.evidence_grounding import EvidenceFactRegistry


def make_registry():
    registry = object.__new__(EvidenceFactRegistry)
    registry._evidence_titles = {
        "ev_usb_case": "빈 USB 보관 케이스",
        "ev_usb_log": "워크스테이션 USB 연결 기록",
    }
    return registry


def test_two_evidence_with_alternative_name():
    registry = make_registry()
    question = (
        "빈 USB 보관 케이스와 시스템 감사 로그에서 "
        "확인된 사실을 각각 정리해 줘."
    )
    result = registry.relevant_evidence_ids(
        question, ["ev_usb_case", "ev_usb_log"]
    )
    assert result == {"ev_usb_case", "ev_usb_log"}


def test_audit_log_alternative_name():
    registry = make_registry()
    result = registry.relevant_evidence_ids(
        "시스템 감사 로그를 설명해 줘.",
        ["ev_usb_case", "ev_usb_log"],
    )
    assert result == {"ev_usb_log"}


def test_undiscovered_evidence_not_selected():
    registry = make_registry()
    result = registry.relevant_evidence_ids(
        "시스템 감사 로그를 설명해 줘.",
        ["ev_usb_case"],
    )
    assert result <= {"ev_usb_case"}
