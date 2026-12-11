import json

import pytest

import ai_case_file.stage011f_experiment as experiment
from ai_case_file.gemini_transport import GeminiHTTPResponse
from ai_case_file.repository import load_case, load_case_v2


class FakeSequenceHTTP:
    is_real_network = False

    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = []

    def post_json(self, **kwargs):
        self.calls.append(kwargs)
        payload = self.payloads[len(self.calls) - 1]
        return GeminiHTTPResponse(
            status_code=200,
            body={
                "candidates": [
                    {
                        "content": {"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]},
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 100,
                    "candidatesTokenCount": 20,
                    "totalTokenCount": 120,
                },
            },
        )


ACCESS_FACTS = [
    "access-log.authenticated-at",
    "access-log.card-id",
    "access-log.assignment",
]


def valid_payloads():
    return [
        {"reply": "관련 출입 사실을 선택했어요.", "evidence_ids": ["ev_access_log"], "fact_ids": ACCESS_FACTS},
        {"reply": "관련 시각을 선택했어요.", "evidence_ids": ["ev_access_log"], "fact_ids": ["access-log.authenticated-at"]},
        {"reply": "기록과 가설을 구분할게요.", "evidence_ids": ["ev_access_log"], "fact_ids": ACCESS_FACTS},
        {"reply": "힌트예요. 기록으로 확인되는 범위와 추론을 구분해 보세요.", "evidence_ids": [], "fact_ids": []},
        {"reply": "네, 카드 기록과 실제 사용자를 구분하자는 가설이었어요.", "evidence_ids": [], "fact_ids": []},
        {"reply": "기록만으로 전체 유출을 확정할 수는 없어요.", "evidence_ids": ["ev_access_log"], "fact_ids": ACCESS_FACTS},
    ]


def test_plan_has_six_cases_hard_cap_and_no_retry():
    plan = experiment.experiment_plan()
    assert experiment.MAX_HTTP_REQUESTS == 6
    assert len(plan["cases"]) == 6
    assert plan["maximum_http_requests"] == 6
    assert plan["automatic_retries"] == 0
    assert plan["stop_on_error_fallback_or_failed_check"] is True


def test_first_case_is_previous_failure_and_memory_case_has_prior_turns():
    cases = experiment.experiment_plan()["cases"]
    assert cases[0]["id"] == "grounding-access-record"
    assert cases[0]["message"] == "출입 카드 기록에서 확인된 사실만 설명해 줘."
    assert cases[4]["id"] == "detective-memory-grounded"
    assert len(cases[4]["prior_turns"]) >= 2


def test_default_runner_is_network_free():
    result = experiment.run_experiment()
    assert result["status"] == "NOT_RUN"
    assert result["http_request_count"] == 0
    assert result["results"] == []


@pytest.mark.parametrize(
    ("data", "free", "billing"),
    [(False, False, False), (True, False, False), (True, True, False)],
)
def test_execute_requires_new_explicit_confirmations(data, free, billing):
    with pytest.raises(RuntimeError):
        experiment.run_experiment(
            execute=True,
            approved_external_data=data,
            confirmed_free_tier=free,
            confirmed_no_billing=billing,
        )


def test_fake_full_run_records_model_and_hybrid_outputs_separately(monkeypatch):
    fake = FakeSequenceHTTP(valid_payloads())
    monkeypatch.setattr(experiment, "UrllibGeminiHTTPTransport", lambda: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    result = experiment.run_experiment(
        execute=True,
        approved_external_data=True,
        confirmed_free_tier=True,
        confirmed_no_billing=True,
    )
    assert result["status"] == "COMPLETED", (len(result["results"]), result["results"][-1])
    assert result["http_request_count"] == 6
    assert all(item["automatic_result"] == "PASS" for item in result["results"])
    first = result["results"][0]
    assert first["validated_model_reply"] == "관련 출입 사실을 선택했어요."
    assert "22:41:02" in first["hybrid_reply"]
    assert first["checks"] == {
        "service_guard": True,
        "fact_selection": True,
        "server_source_text": True,
    }


def test_failed_fact_selection_stops_after_first_request(monkeypatch):
    bad = [{"reply": "하나만 골랐어요.", "evidence_ids": ["ev_access_log"], "fact_ids": ["access-log.authenticated-at"]}]
    fake = FakeSequenceHTTP(bad)
    monkeypatch.setattr(experiment, "UrllibGeminiHTTPTransport", lambda: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    result = experiment.run_experiment(
        execute=True,
        approved_external_data=True,
        confirmed_free_tier=True,
        confirmed_no_billing=True,
    )
    assert result["status"] == "STOPPED_EARLY"
    assert result["http_request_count"] == 1
    assert result["results"][0]["automatic_result"] == "FAIL"
    assert result["results"][0]["validated_model_reply"] is None


def test_fake_payload_contains_only_discovered_access_facts(monkeypatch):
    fake = FakeSequenceHTTP(valid_payloads())
    monkeypatch.setattr(experiment, "UrllibGeminiHTTPTransport", lambda: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    experiment.run_experiment(
        execute=True,
        approved_external_data=True,
        confirmed_free_tier=True,
        confirmed_no_billing=True,
    )
    serialized = json.dumps(fake.calls[0]["payload"], ensure_ascii=False)
    case = load_case("ai-lab-secret")
    bundle = load_case_v2(case.id)
    assert "access-log.authenticated-at" in serialized
    assert "usb-log.connected-at" not in serialized
    assert case.solution.rationale not in serialized
    assert "reasoning_rubric" not in serialized
    for knowledge in bundle.private.agent_knowledge:
        for secret in knowledge.private_secrets:
            assert secret not in serialized


def test_environment_is_restored_after_fake_execution(monkeypatch):
    fake = FakeSequenceHTTP(valid_payloads())
    monkeypatch.setattr(experiment, "UrllibGeminiHTTPTransport", lambda: fake)
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    monkeypatch.setenv("AI_CASE_EXTERNAL_CALLS_ENABLED", "false")
    monkeypatch.setenv("AI_CASE_DETECTIVE_PROVIDER", "rules")
    experiment.run_experiment(
        execute=True,
        approved_external_data=True,
        confirmed_free_tier=True,
        confirmed_no_billing=True,
    )
    assert experiment.os.environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] == "false"
    assert experiment.os.environ["AI_CASE_DETECTIVE_PROVIDER"] == "rules"
