import json

import pytest

from ai_case_file.agent_runtime import DETECTIVE_ID
from ai_case_file.detective_dialogue import (
    DetectiveDialogueService,
    DetectiveTransportOutput,
)
from ai_case_file.engine import InvestigationEngine
from ai_case_file.evidence_grounding import (
    EvidenceFact,
    EvidenceFactDocument,
    EvidenceFactRegistry,
    extract_normalized_times,
    parse_canonical_time,
    times_compatible,
)
from ai_case_file.gemini_transport import GeminiSuspectTransport
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.repository import PROJECT_ROOT, load_case, load_case_v2


class StaticTransport:
    provider = "gemini"
    model = "gemini-3.5-flash-lite"

    def __init__(self, reply, *, evidence_ids=None, fact_ids=None):
        self.output = DetectiveTransportOutput(
            reply=reply,
            evidence_ids=evidence_ids or [],
            fact_ids=fact_ids or [],
            provider=self.provider,
            model=self.model,
            mode="mock",
        )
        self.prompts = []

    def generate_detective_reply(self, invocation, prompt, decision):
        self.prompts.append(prompt)
        return self.output


class NoHTTP:
    is_real_network = False

    def __init__(self):
        self.calls = []

    def post_json(self, **kwargs):
        self.calls.append(kwargs)
        raise AssertionError("network must not be used")


def context(transport):
    case = load_case("ai-lab-secret")
    bundle = load_case_v2(case.id)
    session = InvestigationEngine().create_session(case)
    return DetectiveDialogueService(transport), session, case, bundle


def ask(service, session, case, bundle, message, hint=False):
    return service.respond(
        session=session,
        case=case,
        bundle=bundle,
        message=message,
        ui_hint_requested=hint,
    )


def registry():
    case = load_case("ai-lab-secret")
    return EvidenceFactRegistry.load(case, PROJECT_ROOT)


def test_equivalent_minute_time_notations_normalize():
    variants = ["22:41", "22시 41분", "오후 10시 41분"]
    values = [extract_normalized_times(item)[0] for item in variants]
    assert {(item.hour, item.minute, item.precision) for item in values} == {
        (22, 41, "minute")
    }


def test_second_precision_is_preserved_and_compared_exactly():
    allowed = parse_canonical_time("22:41:02", "second")
    exact = extract_normalized_times("22시 41분 2초")[0]
    wrong = extract_normalized_times("22:41:59")[0]
    assert times_compatible(exact, allowed)
    assert not times_compatible(wrong, allowed)


def test_minute_representation_can_refer_to_second_precision_record():
    allowed = parse_canonical_time("22:41:02", "second")
    minute = extract_normalized_times("오후 10시 41분")[0]
    assert times_compatible(minute, allowed)


def test_nonexistent_time_is_rejected():
    with pytest.raises(ValueError, match="misattributed"):
        registry().validate_time_mentions(
            "23:59에 인증됐어요.", ["access-log.authenticated-at"]
        )


def test_time_from_another_evidence_is_rejected():
    with pytest.raises(ValueError, match="misattributed"):
        registry().validate_time_mentions(
            "22:43:18에 인증됐어요.", ["access-log.authenticated-at"]
        )


def test_wrong_subject_action_relation_is_rejected():
    selected = registry().validate_selection(
        ["access-log.assignment"], ["ev_access_log"]
    )
    with pytest.raises(ValueError, match="subject-action"):
        registry().validate_subject_action_claims(
            "윤서진이 직접 연구실 문을 열었다.", selected
        )


def test_allowed_fact_selection_uses_server_original_value():
    transport = StaticTransport(
        "관련 기록을 선택했어요.",
        evidence_ids=["ev_access_log"],
        fact_ids=["access-log.authenticated-at"],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    result = ask(service, session, case, bundle, "출입 카드 기록의 시각을 알려 줘")
    assert result.mode == "mock"
    assert "22:41:02" in result.reply
    assert result.fact_ids == ["access-log.authenticated-at"]
    assert result.diagnostics["grounding_mode"] == "server_verified_facts"


def test_undiscovered_fact_selection_is_blocked():
    transport = StaticTransport(
        "선택했어요.",
        evidence_ids=["ev_usb_log"],
        fact_ids=["usb-log.connected-at"],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    result = ask(service, session, case, bundle, "출입 기록을 설명해 줘")
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "fact_access_violation"


def test_unknown_fact_selection_is_blocked():
    transport = StaticTransport("선택했어요.", fact_ids=["missing.fact"])
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "사건 사실을 설명해 줘")
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "fact_access_violation"


def test_user_hypothesis_is_not_converted_to_fact():
    transport = StaticTransport("그 가설의 근거를 먼저 듣고 싶어요.")
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "윤서진이 범인인 것 같아요")
    assert result.mode == "mock"
    assert result.fact_ids == []
    assert "범인입니다" not in result.reply


def test_user_hypothesis_cannot_be_reframed_as_observed_action():
    transport = StaticTransport("윤서진이 직접 연구실 문을 열었다고 볼 수 있어요.")
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    result = ask(service, session, case, bundle, "윤서진이 범인인 것 같아요")
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "grounding_claim_violation"


def test_correct_evidence_id_with_wrong_time_is_rejected():
    transport = StaticTransport(
        "출입 시각은 22:41:59입니다.",
        evidence_ids=["ev_access_log"],
        fact_ids=["access-log.authenticated-at"],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    result = ask(service, session, case, bundle, "출입 카드 기록을 설명해 줘")
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "unsupported_time"


def test_important_fact_display_does_not_use_generated_wording():
    transport = StaticTransport(
        "카드 기록은 대충 밤늦게예요.",
        evidence_ids=["ev_access_log"],
        fact_ids=["access-log.authenticated-at"],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    result = ask(service, session, case, bundle, "출입 카드 기록을 설명해 줘")
    assert "대충" not in result.reply
    assert result.reply == "확인된 기록을 그대로 정리하면, 출입 로그의 정확한 인증 시각은 22:41:02입니다."


def test_general_dialogue_keeps_generated_natural_language():
    transport = StaticTransport("반가워요! 어떤 생각을 나누고 싶나요?")
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "안녕, 한별아")
    assert result.mode == "mock"
    assert result.reply == "반가워요! 어떤 생각을 나누고 싶나요?"
    assert result.fact_ids == []


def test_detective_memory_remains_isolated_and_uses_verified_reply():
    transport = StaticTransport("그 가설을 기억해 둘게요.")
    service, session, case, bundle = context(transport)
    ask(service, session, case, bundle, "제 가설을 기억해 주세요")
    memory = service.runtime.memory_for(session, DETECTIVE_ID)
    assert [item.role for item in memory] == ["user", "assistant"]
    assert "그 가설" in memory[-1].content
    assert "yoon-seojin" not in session.agent_memories


def test_explicit_hint_policy_remains_python_owned():
    transport = StaticTransport("힌트예요. 현재 기록의 의미를 한 단계만 생각해 보세요.")
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "힌트를 하나 주세요")
    assert result.hint_authorized is True
    assert result.mode == "mock"


def test_unauthorized_generated_hint_still_falls_back():
    transport = StaticTransport("다음에는 카드 리더를 조사해 보세요.")
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "제 생각을 들어 주세요")
    assert result.mode == "fallback"
    assert result.diagnostics["sanitized_error_category"] == "unauthorized_hint"


def test_failed_generated_response_is_not_saved_to_memory():
    marker = "23:59 RAW-FAILED"
    transport = StaticTransport(marker)
    service, session, case, bundle = context(transport)
    result = ask(service, session, case, bundle, "사건 사실을 말해 줘")
    memory = json.dumps(
        [item.model_dump() for item in service.runtime.memory_for(session, DETECTIVE_ID)],
        ensure_ascii=False,
    )
    assert result.mode == "fallback"
    assert marker not in memory


def test_suspect_gemini_payload_remains_text_only():
    transport = GeminiSuspectTransport(
        http_transport=NoHTTP(),
        gate=RemoteProviderGate("gemini", False, "GEMINI_API_KEY", True),
        max_output_tokens=128,
    )
    payload = transport.build_payload(
        [{"role": "system", "content": "system"}, {"role": "user", "content": "question"}]
    )
    assert payload["generationConfig"] == {"maxOutputTokens": 128}


def test_existing_reasoning_contract_remains_70_plus_not_evaluated_30():
    case = load_case("ai-lab-secret")
    assert sum(case.reasoning_rubric.evidence_points.values()) == 25
    assert case.reasoning_rubric.logical_reasoning_max == 30


def test_registry_is_case_scoped_and_not_case001_global_logic():
    original = load_case("ai-lab-secret")
    other_evidence = original.evidence[0].model_copy(
        update={"id": "ev-clock", "title": "시계 기록"}
    )
    other_case = original.model_copy(
        update={"id": "synthetic-case", "evidence": [other_evidence]}
    )
    document = EvidenceFactDocument(
        case_id="synthetic-case",
        facts=[
            EvidenceFact(
                fact_id="clock.observed-at",
                evidence_id="ev-clock",
                subject="시계",
                predicate="observed_at",
                value="07:05",
                value_type="time",
                time_precision="minute",
                source_text="시계에는 07:05가 표시되어 있습니다.",
                source_kind="physical_observation",
            )
        ],
    )
    custom = EvidenceFactRegistry(document, other_case)
    assert custom.validate_selection(["clock.observed-at"], ["ev-clock"])[0].value == "07:05"


def test_fact_source_kind_keeps_statement_distinct_from_objective_record():
    objective = EvidenceFact(
        fact_id="record.time",
        evidence_id="ev_access_log",
        subject="출입 로그",
        predicate="recorded_at",
        value="22:41",
        value_type="time",
        time_precision="minute",
        source_text="출입 로그에는 22:41이 기록되어 있습니다.",
        source_kind="objective_record",
    )
    statement = objective.model_copy(
        update={
            "fact_id": "statement.time",
            "subject": "용의자 진술",
            "source_text": "용의자는 22:41이라고 진술했습니다.",
            "source_kind": "statement",
        }
    )
    assert objective.source_kind == "objective_record"
    assert statement.source_kind == "statement"


def test_prompt_contains_only_discovered_fact_registry_entries():
    transport = StaticTransport(
        "선택했어요.",
        evidence_ids=["ev_access_log"],
        fact_ids=["access-log.authenticated-at"],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]
    ask(service, session, case, bundle, "출입 카드 기록을 설명해 줘")
    serialized = json.dumps(transport.prompts[0], ensure_ascii=False)
    assert "access-log.authenticated-at" in serialized
    assert "usb-log.connected-at" not in serialized
    assert case.solution.rationale not in serialized


def test_external_calls_disabled_means_zero_http_requests():
    fake = NoHTTP()
    transport = GeminiSuspectTransport(
        http_transport=fake,
        gate=RemoteProviderGate("gemini", False, "GEMINI_API_KEY", True),
        credential_provider=lambda: "fake-key",
    )
    assert transport.public_status()["external_calls_enabled"] is False
    assert fake.calls == []


def test_user_attributed_time_and_objective_records_can_be_compared():
    transport = StaticTransport(
        "사용자가 전달한 진술에 따르면 윤서진은 "
        "21:50에 퇴실했다고 주장합니다. "
        "출입 카드 인증 기록은 22:41:02이고 "
        "USB 연결 기록은 22:43:18입니다.",
        evidence_ids=["ev_access_log", "ev_usb_log"],
        fact_ids=[
            "access-log.authenticated-at",
            "usb-log.connected-at",
        ],
    )
    service, session, case, bundle = context(transport)
    session.discovered_evidence = [
        "ev_access_log",
        "ev_usb_log",
    ]

    result = ask(
        service, session, case, bundle,
        "윤서진이 21:50에 퇴실했다고 말했어. "
        "출입 카드 리더 기록과 워크스테이션 USB 연결 기록을 "
        "비교해 줘. 실제 조작자는 단정하지 마.",
    )

    assert result.mode == "mock", result.fallback_reason
    assert "21:50" in result.reply
    assert "22:41:02" in result.reply
    assert "22:43:18" in result.reply
    assert "진술" in result.reply or "사용자가" in result.reply
