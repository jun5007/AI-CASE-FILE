import json

from ai_case_file.engine import InvestigationEngine
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.repository import PROJECT_ROOT, load_case


def mentor_fixture(evidence_ids=None):
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    session.discovered_evidence = list(
        evidence_ids or ["ev_usb_case", "ev_usb_log", "ev_access_log"]
    )
    service = GenerativeAssistant()
    service.mentor_provider = "local_transformers"
    return service, session, case


def test_short_mentor_prompt_contains_only_discovered_public_evidence():
    service, session, case = mentor_fixture(["ev_usb_case"])
    prompt = service.build_mentor_question_prompt(
        "윤서진이 의심됩니다.", session, case
    )
    payload = json.loads(prompt[1]["content"])
    serialized = json.dumps(prompt, ensure_ascii=False)

    assert [item["id"] for item in payload["discovered_evidence"]] == [
        "ev_usb_case"
    ]
    assert set(payload["discovered_evidence"][0]) == {"id", "title", "summary"}
    assert "ev_usb_log" not in serialized
    assert case.solution.rationale not in serialized
    assert all(
        relation.description not in serialized
        for relation in case.reasoning_rubric.claim_evidence_relations
    )


def test_valid_short_mentor_question_is_real_model_mode(monkeypatch):
    service, session, case = mentor_fixture()
    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: "연구실에 들어온 기록만으로 자료 유출을 확정할 수 있을까요?",
    )

    result = service.reply(
        "윤서진이 22시 41분에 들어왔으니 범인이라고 생각합니다.",
        session,
        case,
        mentor=True,
    )

    assert result.mode == "generative"
    assert result.provider == "local_transformers"
    assert result.reply.endswith("?")
    assert result.reply.count("?") == 1


def test_long_or_multi_sentence_mentor_output_falls_back(monkeypatch):
    service, session, case = mentor_fixture()
    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: "확인했습니다. " + "근거를 더 검토할 수 있을까요" * 12 + "?",
    )

    result = service.reply("윤서진이 의심됩니다.", session, case, mentor=True)

    assert result.mode == "fallback"
    assert result.provider == "rules"
    assert "length" in result.fallback_reason or "one sentence" in result.fallback_reason


def test_hidden_evidence_and_unavailable_id_are_blocked(monkeypatch):
    service, session, case = mentor_fixture(["ev_usb_case"])
    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: "파손된 보안 봉인과 ev_broken_seal도 확인했나요?",
    )

    result = service.reply("USB 케이스를 찾았습니다.", session, case, mentor=True)

    assert result.mode == "fallback"
    assert result.provider == "rules"
    assert "unavailable evidence ID" in result.fallback_reason


def test_private_answer_or_new_fact_is_blocked(monkeypatch):
    service, session, case = mentor_fixture()
    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: "범인은 윤서진이라고 확정해도 될까요?",
    )
    answer_leak = service.reply("윤서진이 의심됩니다.", session, case, mentor=True)
    assert answer_leak.mode == "fallback"
    assert "answer" in answer_leak.fallback_reason

    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: "23시 59분의 새로운 접속 기록도 확인했나요?",
    )
    new_fact = service.reply("윤서진이 의심됩니다.", session, case, mentor=True)
    assert new_fact.mode == "fallback"
    assert "ungrounded factual token" in new_fact.fallback_reason


def test_short_mentor_generation_failure_falls_back(monkeypatch):
    service, session, case = mentor_fixture()
    monkeypatch.setattr(
        service,
        "_generate_mentor_question",
        lambda _: (_ for _ in ()).throw(TimeoutError("generation timeout")),
    )

    result = service.reply("근거가 충분한가요?", session, case, mentor=True)

    assert result.mode == "fallback"
    assert "generation timeout" in result.fallback_reason


def test_short_mentor_uses_bounded_tokens_and_generation_time(monkeypatch):
    service, _, _ = mentor_fixture()
    captured = {}

    def fake_generate(messages, *, max_new_tokens, max_time):
        captured.update(
            messages=messages,
            max_new_tokens=max_new_tokens,
            max_time=max_time,
        )
        return "어떤 반대 가능성을 더 검토할 수 있을까요?"

    monkeypatch.setattr(service, "_generate_text", fake_generate)
    result = service._generate_mentor_question([{"role": "user", "content": "x"}])

    assert result.endswith("?")
    assert captured["max_new_tokens"] == 48
    assert captured["max_time"] == 30


def test_rules_default_and_frontend_preserve_mentor_target(monkeypatch):
    monkeypatch.delenv("AI_CASE_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("AI_CASE_MENTOR_PROVIDER", raising=False)
    service = GenerativeAssistant()
    script = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")

    assert service.provider == "rules"
    assert service.mentor_provider == "rules"
    assert ": [selected, null]" in script
