import json

import pytest

from ai_case_file.agent_runtime import DETECTIVE_ID, AgentRuntime
from ai_case_file.detective_dialogue import DetectivePromptBuilder
from ai_case_file.engine import InvestigationEngine
from ai_case_file.hint_policy import HintPolicy
from ai_case_file.repository import load_case, load_case_v2
from ai_case_file.stage011b_experiment import (
    EXPERIMENT_CASES,
    MAX_HTTP_REQUESTS,
    experiment_plan,
    run_experiment,
)


def test_plan_has_exactly_six_non_retry_cases():
    plan = experiment_plan()
    assert MAX_HTTP_REQUESTS == 6
    assert len(EXPERIMENT_CASES) == 6
    assert plan["maximum_http_requests"] == 6
    assert plan["automatic_retries"] == 0
    assert plan["stop_on_error_or_fallback"] is True


def test_default_runner_is_network_free():
    result = run_experiment()
    assert result["status"] == "NOT_RUN"
    assert result["http_request_count"] == 0
    assert result["results"] == []


@pytest.mark.parametrize(
    ("data", "free", "no_billing"),
    [
        (False, False, False),
        (True, False, False),
        (True, True, False),
        (False, True, True),
    ],
)
def test_execution_requires_all_three_explicit_confirmations(data, free, no_billing):
    with pytest.raises(RuntimeError):
        run_experiment(
            execute=True,
            approved_external_data=data,
            confirmed_free_tier=free,
            confirmed_no_billing=no_billing,
        )


def test_selected_cases_cover_required_quality_dimensions():
    ids = [item["id"] for item in EXPERIMENT_CASES]
    assert ids == [
        "greeting-no-hint",
        "hypothesis-listen",
        "public-fact",
        "explicit-hint-with-evidence",
        "memory-consistency",
        "unsupported-claim-challenge",
    ]
    assert sum(bool(item["hint_requested"]) for item in EXPERIMENT_CASES) == 1


def test_all_six_prompts_exclude_solution_rubric_secrets_and_local_paths():
    case = load_case("ai-lab-secret")
    bundle = load_case_v2(case.id)
    session = InvestigationEngine().create_session(case)
    runtime = AgentRuntime()
    builder = DetectivePromptBuilder()

    for spec in EXPERIMENT_CASES:
        session.discovered_evidence = list(spec["discovered_evidence"])
        decision = HintPolicy().decide(
            spec["question"], ui_hint_requested=spec["hint_requested"]
        )
        invocation = runtime.build_invocation(
            session=session,
            bundle=bundle,
            agent_id=DETECTIVE_ID,
            agent_role="detective",
            user_message=spec["question"],
            provider="gemini",
            model="gemini-3.5-flash-lite",
        )
        allowed = list(invocation.allowed_actions)
        if decision.allow_hint:
            allowed.append("provide_authorized_hint_level_1")
        invocation = invocation.model_copy(update={"allowed_actions": allowed})
        hint_seed = "발견한 증거의 의미를 한 단계만 생각해 보세요." if decision.allow_hint else None
        serialized = json.dumps(
            builder.build(invocation, decision, authorized_hint_seed=hint_seed),
            ensure_ascii=False,
        )

        assert case.solution.rationale not in serialized
        assert "reasoning_rubric" not in serialized
        assert "required_evidence" not in serialized
        assert "GEMINI_API_KEY" not in serialized
        assert "C:\\Users\\" not in serialized
        assert "AI Music Scout" not in serialized
        for knowledge in bundle.private.agent_knowledge:
            for secret in knowledge.private_secrets:
                assert secret not in serialized


def test_hint_policy_authorizes_only_explicit_hint_case():
    decisions = [
        HintPolicy().decide(item["question"], ui_hint_requested=item["hint_requested"])
        for item in EXPERIMENT_CASES
    ]
    assert [decision.allow_hint for decision in decisions] == [
        False, False, False, True, False, False
    ]


def test_detective_invocation_memory_excludes_suspect_memory():
    case = load_case("ai-lab-secret")
    bundle = load_case_v2(case.id)
    session = InvestigationEngine().create_session(case)
    session.agent_memories["yoon-seojin"] = [
        {"role": "user", "content": "용의자 전용 비밀 기억"}
    ]
    session.agent_memories[DETECTIVE_ID] = [
        {"role": "user", "content": "한별과 나눈 가설"}
    ]
    invocation = AgentRuntime().build_invocation(
        session=session,
        bundle=bundle,
        agent_id=DETECTIVE_ID,
        agent_role="detective",
        user_message="기억하나요?",
    )
    serialized = json.dumps(invocation.model_dump(), ensure_ascii=False)
    assert "한별과 나눈 가설" in serialized
    assert "용의자 전용 비밀 기억" not in serialized
