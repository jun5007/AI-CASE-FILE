import json

from ai_case_file.engine import InvestigationEngine
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.vlm import VisualAnalyzer


def test_llm_prompt_contains_only_discovered_evidence_and_public_statements():
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)
    engine.inspect(session, case, 0.10, 0.70)
    suspect = next(item for item in case.suspects if item.id == "park-minho")

    prompt = GenerativeAssistant().build_prompt("USB 기록을 설명해 줘", session, case, suspect)
    payload = json.loads(prompt[1]["content"])
    serialized = prompt[1]["content"]

    assert [item["id"] for item in payload["discovered_evidence"]] == ["ev_usb_case"]
    assert "ev_usb_log" not in serialized
    assert "usb" not in payload["role_context"]["available_statements"]
    assert case.solution.rationale not in serialized
    assert case.solution.culprit_id not in serialized
    assert all(
        relation.description not in serialized
        for relation in case.reasoning_rubric.evidence_relations
    )
    assert all(
        relation.description not in serialized
        for relation in case.reasoning_rubric.claim_evidence_relations
    )


def test_llm_failure_falls_back_and_filters_untrusted_evidence_ids(monkeypatch):
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    service = GenerativeAssistant()
    service.provider = "local_transformers"
    monkeypatch.setattr(service, "_generate", lambda _: (_ for _ in ()).throw(RuntimeError("offline")))

    result = service.reply("어디부터 볼까?", session, case)

    assert result.mode == "fallback"
    assert result.provider == "rules"
    assert "offline" in result.fallback_reason


def test_plain_llm_output_is_structured_with_discovered_citations():
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)
    for x, y in [(0.10, 0.70), (0.50, 0.30), (0.91, 0.25)]:
        engine.inspect(session, case, x, y)

    raw = """json
[
  {"field_name":"출입 로그","order":1,"description":"22:41:02"},
  {"field_name":"USB 연결 기록","order":2,"description":"22:43:18"}
]"""
    result = GenerativeAssistant._structure_plain_reply(
        raw, "출입 기록과 USB 연결 기록의 시간 순서를 설명해 주세요.", session, case
    )

    assert result["answer"] == "1. 출입 로그: 22:41:02 / 2. USB 연결 기록: 22:43:18"
    assert result["evidence_ids"] == ["ev_usb_log", "ev_access_log"]


def test_vlm_crop_is_bounded_and_metadata_cannot_change_state(monkeypatch):
    monkeypatch.setenv("AI_CASE_VLM_PROVIDER", "metadata")
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)
    analyzer = VisualAnalyzer()
    evidence = case.evidence[0]
    image_path = PROJECT_ROOT / case.image.removeprefix("/")

    result = analyzer.analyze(image_path, evidence)

    assert result.mode == "metadata"
    assert result.actual_model is False
    assert result.validation_status == "NOT_RUN"
    assert result.crop_size[0] > 0 and result.crop_size[1] > 0
    assert session.discovered_evidence == []


def test_vlm_model_failure_falls_back_without_unlocking(monkeypatch):
    monkeypatch.setenv("AI_CASE_VLM_PROVIDER", "smolvlm")
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)
    analyzer = VisualAnalyzer()
    monkeypatch.setattr(analyzer, "_describe", lambda _: (_ for _ in ()).throw(RuntimeError("vlm offline")))

    result = analyzer.analyze(
        PROJECT_ROOT / case.image.removeprefix("/"), case.evidence[0]
    )

    assert result.mode == "fallback"
    assert result.provider == "rules"
    assert "vlm offline" in result.fallback_reason
    assert session.discovered_evidence == []
