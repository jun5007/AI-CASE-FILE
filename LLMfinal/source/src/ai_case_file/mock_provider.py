from __future__ import annotations

from pathlib import Path

from .llm import LLMReply
from .models import (
    CaseData,
    Evidence,
    InvestigationReportRequest,
    ReasoningEvaluation,
    ReasoningFeedback,
    SessionState,
)
from .vlm import VisualAnalyzer, VisualObservation


class MockAIProvider:
    """Network-free contract test provider; never a real model execution."""

    provider = "mock"
    model = "contract-test-v1"
    mode = "mock"

    def generate_mentor_question(
        self, message: str, session: SessionState, case: CaseData
    ) -> LLMReply:
        del message, session, case
        return LLMReply(
            reply="이 기록만으로 결론을 확정할 수 있을까요?",
            evidence_ids=[],
            facts=[],
            speculation=None,
            provider=self.provider,
            model=self.model,
            mode=self.mode,
        )

    def observe_scene_crop(
        self, image_path: Path, evidence: Evidence, case=None, request_scope="scene-crop"
    ) -> VisualObservation:
        del case, request_scope
        crop, box = VisualAnalyzer.crop_image(image_path, evidence)
        return VisualObservation(
            observation="테스트용 이미지 관찰입니다.",
            observations=[],
            limitations=["Mock provider 결과입니다."],
            provider=self.provider,
            model=self.model,
            mode=self.mode,
            crop_box=list(box),
            crop_size=list(crop.size),
            image_mime_type="image/png",
            image_bytes=0,
            latency_ms=0,
            validation_status="VALIDATED",
            actual_model=False,
        )

    def generate_reasoning_feedback(
        self,
        request: InvestigationReportRequest,
        session: SessionState,
        case: CaseData,
        evaluation: ReasoningEvaluation,
    ) -> ReasoningFeedback:
        del request, session, case, evaluation
        return ReasoningFeedback(
            core_claims=["Mock 계약 응답입니다."],
            grounded_points=[],
            unsupported_claims=[],
            fact_speculation_issues=[],
            alternative_questions=["다른 설명도 가능한가요?"],
            improvement_questions=[],
            provider=self.provider,
            model=self.model,
            mode=self.mode,
            validation_status="VALIDATED",
        )

