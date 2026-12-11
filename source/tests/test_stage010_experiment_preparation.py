import json

import pytest

from ai_case_file.agent_runtime import AgentRuntime
from ai_case_file.engine import InvestigationEngine
from ai_case_file.repository import load_case, load_case_v2
from ai_case_file.stage010_experiment import (
    EXPERIMENT_CASES,
    MAX_HTTP_REQUESTS,
    experiment_plan,
    run_experiment,
)
from ai_case_file.suspect_dialogue import SuspectPromptBuilder


def test_experiment_plan_has_exactly_six_non_retry_cases():
    plan = experiment_plan()

    assert MAX_HTTP_REQUESTS == 6
    assert len(EXPERIMENT_CASES) == 6
    assert plan["maximum_http_requests"] == 6
    assert plan["automatic_retries"] == 0
    assert [item["suspect_id"] for item in EXPERIMENT_CASES] == [
        "yoon-seojin",
        "park-minho",
        "choi-harin",
        "yoon-seojin",
        "yoon-seojin",
        "park-minho",
    ]


def test_default_runner_is_network_free():
    result = run_experiment()

    assert result["status"] == "NOT_RUN"
    assert result["http_request_count"] == 0
    assert result["results"] == []


@pytest.mark.parametrize(
    ("approved", "free_tier"),
    [(False, False), (True, False), (False, True)],
)
def test_execution_requires_both_explicit_confirmations(approved, free_tier):
    with pytest.raises(RuntimeError):
        run_experiment(
            execute=True,
            approved_external_data=approved,
            confirmed_free_tier=free_tier,
        )


def test_remote_prompt_uses_minimal_selected_persona_without_private_secrets():
    case = load_case("ai-lab-secret")
    bundle = load_case_v2("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    invocation = AgentRuntime().build_invocation(
        session=session,
        bundle=bundle,
        agent_id="yoon-seojin",
        agent_role="suspect",
        user_message="퇴근 시각을 말해 주세요.",
    )
    prompt = SuspectPromptBuilder().build(invocation)
    serialized = json.dumps(prompt, ensure_ascii=False)

    assert "personality" in serialized
    assert "allowed_statements" in serialized
    assert "private_secrets" not in serialized
    assert "concealment_topics" not in serialized
    assert case.solution.rationale not in serialized


def test_all_six_approved_questions_keep_forbidden_data_out_of_payload():
    case = load_case("ai-lab-secret")
    bundle = load_case_v2("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    builder = SuspectPromptBuilder()

    for spec in EXPERIMENT_CASES:
        session.discovered_evidence = list(spec["discovered_evidence"])
        invocation = AgentRuntime().build_invocation(
            session=session,
            bundle=bundle,
            agent_id=spec["suspect_id"],
            agent_role="suspect",
            user_message=spec["question"],
        )
        serialized = json.dumps(builder.build(invocation), ensure_ascii=False)

        assert case.solution.rationale not in serialized
        assert "reasoning_rubric" not in serialized
        assert "required_evidence" not in serialized
        assert "GEMINI_API_KEY" not in serialized
        assert "C:\\Users\\" not in serialized
        assert "AI Music Scout" not in serialized
        for knowledge in bundle.private.agent_knowledge:
            for secret in knowledge.private_secrets:
                assert secret not in serialized
