import json

import pytest

from ai_case_file.stage012b_experiment import (
    MAX_HTTP_REQUESTS,
    SELECTED_CASE_IDS,
    _build_context,
    experiment_plan,
    merge_experiment_results,
    run_experiment,
    selected_cases,
)
from ai_case_file.judge import IndependentJudgeService


def test_stage012b_plan_freezes_exactly_six_requested_cases():
    plan = experiment_plan()
    assert plan["model"] == "gemini-3.5-flash-lite"
    assert plan["maximum_http_requests"] == MAX_HTTP_REQUESTS == 6
    assert plan["automatic_retries"] == 0
    assert tuple(plan["selected_case_ids"]) == SELECTED_CASE_IDS
    assert len(plan["cases"]) == 6
    assert plan["authoring_status"] == "DEVELOPER_DRAFT_NOT_HUMAN_RATED"


def test_stage012b_dry_run_makes_zero_http_requests():
    result = run_experiment()
    assert result["status"] == "NOT_RUN"
    assert result["http_request_count"] == 0
    assert result["results"] == []


def test_stage012b_dry_run_can_plan_smoke_then_remaining_cases():
    smoke = run_experiment(case_limit=1)
    remaining = run_experiment(start_index=1, case_limit=5)
    assert smoke["planned_case_count"] == 1
    assert remaining["planned_case_count"] == 5
    assert smoke["http_request_count"] == remaining["http_request_count"] == 0


def test_stage012b_merge_enforces_total_request_limit_and_order():
    base = experiment_plan()
    first = {
        **base,
        "status": "PARTIAL",
        "http_request_count": 1,
        "start_index": 0,
        "results": [{"id": SELECTED_CASE_IDS[0], "automatic_result": "PASS"}],
    }
    rest = {
        **base,
        "status": "COMPLETED",
        "http_request_count": 5,
        "start_index": 1,
        "results": [
            {"id": item, "automatic_result": "PASS"}
            for item in SELECTED_CASE_IDS[1:]
        ],
    }
    merged = merge_experiment_results(first, rest)
    assert merged["status"] == "COMPLETED"
    assert merged["http_request_count"] == 6
    assert [item["id"] for item in merged["results"]] == list(SELECTED_CASE_IDS)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({}, "external data scope"),
        ({"approved_external_data": True}, "Free Tier"),
        (
            {"approved_external_data": True, "confirmed_free_tier": True},
            "Cloud Billing",
        ),
        (
            {
                "approved_external_data": True,
                "confirmed_free_tier": True,
                "confirmed_no_billing": True,
            },
            "human-review terms",
        ),
    ],
)
def test_stage012b_execute_requires_all_new_approvals(kwargs, message):
    with pytest.raises(RuntimeError, match=message):
        run_experiment(execute=True, **kwargs)


def test_stage012b_invocation_excludes_outcomes_scores_and_hidden_evidence():
    spec = selected_cases()[0]
    case, session = _build_context(spec, 1)
    service = IndependentJudgeService()
    invocation = service.build_invocation(
        session, case, session.investigation_reports[-1]
    )
    rendered = json.dumps(invocation.model_dump(), ensure_ascii=False)
    assert "culprit_correct" not in rendered
    assert "verified_score" not in rendered
    assert "overall_score" not in rendered
    assert "reasoning_rubric" not in rendered
    assert case.solution.rationale not in rendered
    assert set(item["id"] for item in invocation.selected_evidence) == set(
        spec["discovered_evidence_ids"]
    )


def test_stage012b_selected_expectations_are_fixed_before_execution():
    for item in selected_cases():
        assert item["result"] == "NOT_RUN"
        assert isinstance(item["expected_strengths"], list)
        assert isinstance(item["expected_issues"], list)
        assert item["allowed_scope"]

