from ai_case_file.engine import InvestigationEngine
from ai_case_file.evaluation import ReasoningEvaluator
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.mock_provider import MockAIProvider
from ai_case_file.models import InvestigationReportRequest
from ai_case_file.provider_contracts import (
    MentorQuestionProvider,
    ReasoningFeedbackProvider,
    SceneCropProvider,
)
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.reasoning_feedback import ReasoningFeedbackService
from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.vlm import VisualAnalyzer


def test_runtime_services_implement_stable_provider_contracts():
    assert isinstance(GenerativeAssistant(), MentorQuestionProvider)
    assert isinstance(VisualAnalyzer(), SceneCropProvider)
    assert isinstance(ReasoningFeedbackService(), ReasoningFeedbackProvider)


def test_mock_provider_is_explicit_and_never_changes_session_state():
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    before = session.model_dump()
    mock = MockAIProvider()

    mentor = mock.generate_mentor_question("가설입니다.", session, case)
    visual = mock.observe_scene_crop(
        PROJECT_ROOT / case.image.removeprefix("/"), case.evidence[0]
    )

    assert mentor.provider == visual.provider == "mock"
    assert mentor.mode == visual.mode == "mock"
    assert session.model_dump() == before


def test_mock_feedback_is_not_reported_as_real_model():
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    session.discovered_evidence = [item.id for item in case.evidence]
    request = InvestigationReportRequest(
        culprit_id="yoon-seojin",
        evidence_ids=[item.id for item in case.evidence],
        reasoning="발견한 기록을 시간 순서대로 연결했지만 다른 설명도 검토합니다.",
        contradiction_analysis="진술과 출입 기록의 시간이 서로 충돌한다고 판단했습니다.",
        alternative_analysis="다른 용의자와 카드 또는 계정 오용 가능성도 검토했습니다.",
    )
    evaluation = ReasoningEvaluator().evaluate(request, session, case)

    result = MockAIProvider().generate_reasoning_feedback(
        request, session, case, evaluation
    )

    assert result.provider == "mock"
    assert result.mode == "mock"
    assert result.logical_score is None
    assert result.logical_status == "NOT_EVALUATED"


def test_remote_provider_gate_is_disabled_and_never_exposes_secret(
    monkeypatch,
):
    monkeypatch.delenv("AI_CASE_EXTERNAL_CALLS_ENABLED", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "secret-value-for-test")
    gate = RemoteProviderGate.from_environment("gemini")

    assert gate.key_configured is True
    assert "secret-value-for-test" not in repr(gate)
    assert "secret-value-for-test" not in str(gate.public_status())
    try:
        gate.require_ready()
    except RuntimeError as exc:
        assert "explicit user activation" in str(exc)
    else:
        raise AssertionError("disabled remote gate unexpectedly became ready")


def test_unimplemented_remote_provider_names_fail_closed(monkeypatch):
    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    assistant = GenerativeAssistant()
    assistant.mentor_provider = "gemini"
    visual = VisualAnalyzer()
    visual.provider = "groq"
    feedback = ReasoningFeedbackService()
    feedback.provider = "cloudflare"

    mentor = assistant.generate_mentor_question("가설입니다.", session, case)
    observation = visual.observe_scene_crop(
        PROJECT_ROOT / case.image.removeprefix("/"), case.evidence[0]
    )

    assert mentor.provider == observation.provider == "rules"
    assert mentor.mode == "fallback"
    assert observation.mode == "fallback"
    assert assistant.status()["mentor_ready"] is False
    assert feedback.status()["ready"] is False
    assert "not implemented" in mentor.fallback_reason
    assert "not implemented" in observation.fallback_reason

