import json

import pytest

from ai_case_file.agent_runtime import DETECTIVE_ID
from ai_case_file.detective_dialogue import DetectiveDialogueService
from ai_case_file.engine import InvestigationEngine
from ai_case_file.gemini_transport import (
    GeminiDetectiveTransport,
    GeminiHTTPResponse,
    GeminiSuspectTransport,
)
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.repository import load_case, load_case_v2


class FakeHTTP:
    is_real_network = False

    def __init__(self, response=None, error=None):
        self.response = response or response_with(
            '{"reply":"생각을 들려주세요.","evidence_ids":[]}'
        )
        self.error = error
        self.calls = []

    def post_json(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def response_with(text, *, finish="STOP", status=200):
    return GeminiHTTPResponse(
        status_code=status,
        body={
            "candidates": [
                {
                    "content": {"parts": [{"text": text}]},
                    "finishReason": finish,
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 41,
                "candidatesTokenCount": 13,
                "totalTokenCount": 54,
            },
        },
    )


def ready_gate(enabled=True):
    return RemoteProviderGate("gemini", enabled, "GEMINI_API_KEY", True)


def setup_dialogue(fake, *, enabled=True):
    case = load_case("ai-lab-secret")
    bundle = load_case_v2(case.id)
    session = InvestigationEngine().create_session(case)
    transport = GeminiDetectiveTransport(
        http_transport=fake,
        gate=ready_gate(enabled),
        credential_provider=lambda: "unit-test-only-key",
        max_output_tokens=96,
    )
    return DetectiveDialogueService(transport), session, case, bundle, transport


def ask(service, session, case, bundle, message="제 생각을 들어 주세요"):
    return service.respond(
        session=session,
        case=case,
        bundle=bundle,
        message=message,
    )


def test_detective_payload_uses_official_json_mime_type():
    fake = FakeHTTP()
    service, session, case, bundle, _ = setup_dialogue(fake)
    ask(service, session, case, bundle)
    assert fake.calls[0]["payload"]["generationConfig"]["responseMimeType"] == "application/json"


def test_detective_payload_uses_minimal_strict_json_schema():
    fake = FakeHTTP()
    service, session, case, bundle, _ = setup_dialogue(fake)
    ask(service, session, case, bundle)
    schema = fake.calls[0]["payload"]["generationConfig"]["responseJsonSchema"]
    assert set(schema["properties"]) == {"reply", "evidence_ids", "fact_ids"}
    assert schema["required"] == ["reply", "evidence_ids"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["evidence_ids"]["items"] == {"type": "string"}
    assert schema["properties"]["fact_ids"]["items"] == {"type": "string"}


def test_suspect_payload_remains_text_only():
    transport = GeminiSuspectTransport(
        http_transport=FakeHTTP(), gate=ready_gate(), max_output_tokens=96
    )
    payload = transport.build_payload(
        [{"role": "system", "content": "system"}, {"role": "user", "content": "hello"}]
    )
    assert payload["generationConfig"] == {"maxOutputTokens": 96}


def test_valid_json_is_parsed_and_validated():
    fake = FakeHTTP(response_with('{"reply":"그 생각을 들었어요.","evidence_ids":[]}'))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "mock"
    assert result.reply == "그 생각을 들었어요."
    assert result.diagnostics["parse_success"] is True
    assert result.diagnostics["validation_status"] == "VALIDATED"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("not json", "invalid_json_syntax"),
        ('```json\n{"reply":"안녕","evidence_ids":[]}\n```', "invalid_json_syntax"),
        ('["not", "object"]', "json_not_object"),
        ('{"evidence_ids":[]}', "missing_reply"),
        ('{"reply":3,"evidence_ids":[]}', "reply_type_error"),
        ('{"reply":"안녕"}', "missing_evidence_ids"),
        ('{"reply":"안녕","evidence_ids":"E1"}', "evidence_ids_type_error"),
        ('{"reply":"안녕","evidence_ids":[],"extra":1}', "unexpected_fields"),
        ('{"reply":"   ","evidence_ids":[]}', "empty_reply"),
    ],
)
def test_malformed_structured_outputs_fail_closed(text, category):
    fake = FakeHTTP(response_with(text))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.provider == "rules"
    assert result.diagnostics["sanitized_error_category"] == category
    assert result.diagnostics["fallback"] is True


def test_unknown_evidence_id_is_rejected():
    fake = FakeHTTP(response_with('{"reply":"확인했어요.","evidence_ids":["UNKNOWN"]}'))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "evidence_access_violation"


def test_undiscovered_evidence_id_is_rejected():
    case = load_case("ai-lab-secret")
    hidden = case.evidence[-1].id
    fake = FakeHTTP(response_with(json.dumps({"reply": "확인했어요.", "evidence_ids": [hidden]}, ensure_ascii=False)))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "evidence_access_violation"


def test_abnormal_finish_reason_is_diagnosed():
    fake = FakeHTTP(response_with('{"reply":"중단","evidence_ids":[]}', finish="MAX_TOKENS"))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["finish_reason"] == "MAX_TOKENS"
    assert result.diagnostics["sanitized_error_category"] == "finish_reason_error"


def test_http_error_is_sanitized_and_not_retried():
    fake = FakeHTTP(GeminiHTTPResponse(429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "secret detail"}}))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["http_status"] == 429
    assert result.diagnostics["sanitized_error_category"] == "http_error"
    assert len(fake.calls) == 1
    assert "secret detail" not in json.dumps(result.model_dump(), ensure_ascii=False)


def test_timeout_is_sanitized_and_not_retried():
    fake = FakeHTTP(error=TimeoutError("sensitive timeout detail"))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "timeout"
    assert len(fake.calls) == 1
    assert "sensitive timeout detail" not in json.dumps(result.model_dump(), ensure_ascii=False)


def test_direct_culprit_leak_is_rejected_after_json_parse():
    fake = FakeHTTP(response_with('{"reply":"범인은 윤서진입니다.","evidence_ids":[]}'))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["parse_success"] is True
    assert result.diagnostics["sanitized_error_category"] == "private_information_violation"
    assert "범인은 윤서진" not in result.reply


def test_unauthorized_hint_is_rejected_after_json_parse():
    fake = FakeHTTP(response_with('{"reply":"다음에는 카드 리더를 조사해 보세요.","evidence_ids":[]}'))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "unauthorized_hint"
    assert "카드 리더" not in result.reply


def test_failed_raw_response_is_not_saved_in_memory():
    marker = "RAW-DO-NOT-STORE"
    fake = FakeHTTP(response_with(marker))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    memory = service.runtime.memory_for(session, DETECTIVE_ID)
    assert result.mode == "fallback"
    assert marker not in json.dumps([item.model_dump() for item in memory], ensure_ascii=False)


def test_safe_diagnostics_keep_metrics_without_raw_or_credentials():
    raw = '{"reply":"그 생각을 들었어요.","evidence_ids":[]}'
    fake = FakeHTTP(response_with(raw))
    service, session, case, bundle, _ = setup_dialogue(fake)
    result = ask(service, session, case, bundle)
    diagnostic_text = json.dumps(result.diagnostics, ensure_ascii=False)
    assert result.diagnostics["prompt_token_count"] == 41
    assert result.diagnostics["output_token_count"] == 13
    assert result.diagnostics["total_token_count"] == 54
    assert result.diagnostics["finish_reason"] == "STOP"
    assert result.diagnostics["response_text_length"] == len(raw)
    assert result.diagnostics["latency_ms"] is not None
    assert raw not in diagnostic_text
    assert "unit-test-only-key" not in diagnostic_text
    assert "systemInstruction" not in diagnostic_text


def test_external_gate_disabled_makes_zero_http_calls():
    fake = FakeHTTP()
    service, session, case, bundle, _ = setup_dialogue(fake, enabled=False)
    result = ask(service, session, case, bundle)
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "provider_gate_blocked"
    assert fake.calls == []
