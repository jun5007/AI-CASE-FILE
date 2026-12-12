import pytest

from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry


def get_registry_and_facts():
    case = load_case("ai-lab-secret")
    registry = EvidenceFactRegistry.load(case, PROJECT_ROOT)
    facts = registry.validate_selection(
        ["access-log.authenticated-at", "usb-log.connected-at"],
        ["ev_access_log", "ev_usb_log"],
    )
    return registry, facts


def test_uncertain_suspect_action_is_allowed():
    registry, facts = get_registry_and_facts()
    registry.validate_subject_action_claims(
        "이 기록만으로 윤서진이 직접 USB를 연결했다고 단정할 수 없습니다.",
        facts,
    )


def test_unsupported_suspect_action_is_blocked():
    registry, facts = get_registry_and_facts()
    with pytest.raises(ValueError, match="unsupported"):
        registry.validate_subject_action_claims(
            "윤서진이 직접 USB를 연결했습니다.",
            facts,
        )


def test_unsupported_action_denial_is_also_blocked():
    registry, facts = get_registry_and_facts()
    with pytest.raises(ValueError, match="unsupported"):
        registry.validate_subject_action_claims(
            "윤서진이 직접 USB를 연결하지 않았다는 사실이 확인됐습니다.",
            facts,
        )
