import json
from types import SimpleNamespace

from ai_case_file.detective_dialogue import DetectivePromptBuilder


class Turn:
    def __init__(self, role, content):
        self.role = role
        self.content = content

    def model_dump(self):
        return {"role": self.role, "content": self.content}


def build_prompt(memory):
    invocation = SimpleNamespace(
        agent_role="detective",
        accessible_case_info={"case": {"title": "테스트 사건"}},
        public_evidence=[],
        allowed_actions=["general_dialogue"],
        memory=memory,
        user_message="내가 방금 어떤 질문을 했어?",
    )
    decision = SimpleNamespace(
        intent=SimpleNamespace(value="general_dialogue"),
        allow_hint=False,
    )
    return DetectivePromptBuilder().build(
        invocation,
        decision,
        authorized_hint_seed=None,
    )


def test_recent_message_rule_and_order():
    memory = [
        Turn("user", "출입 기록은?"),
        Turn("assistant", "아직 확인되지 않았어요."),
        Turn("user", "너는 누구야?"),
        Turn("assistant", "저는 한별이에요."),
    ]
    prompt = build_prompt(memory)
    system = json.loads(prompt[0]["content"])
    rules = " ".join(system["rules"])

    assert "가장 최근" in rules
    assert "추측하지 않는다" in rules
    assert prompt[-3]["content"] == "너는 누구야?"
    assert prompt[-1]["content"] == "내가 방금 어떤 질문을 했어?"


def test_empty_memory_stays_valid():
    prompt = build_prompt([])
    assert len(prompt) == 2
    assert prompt[-1]["role"] == "user"


def test_last_prior_user_message_is_exact():
    memory = [
        Turn("user", "출입 기록은?"),
        Turn("assistant", "확인 중이에요."),
        Turn("user", "너는 누구야?"),
        Turn("assistant", "한별이에요."),
    ]
    prompt = build_prompt(memory)
    system = json.loads(prompt[0]["content"])
    assert system["last_prior_user_message"] == "너는 누구야?"


def test_no_prior_user_message():
    prompt = build_prompt([])
    system = json.loads(prompt[0]["content"])
    assert system["last_prior_user_message"] is None
