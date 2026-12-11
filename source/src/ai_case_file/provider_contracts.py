from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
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
    from .vlm import VisualObservation
    from .agent_runtime import AgentInvocation
    from .suspect_dialogue import AgentTransportOutput, SuspectQuestionIntent


@runtime_checkable
class MentorQuestionProvider(Protocol):
    def generate_mentor_question(
        self, message: str, session: "SessionState", case: "CaseData"
    ) -> "LLMReply": ...


@runtime_checkable
class SceneCropProvider(Protocol):
    def observe_scene_crop(
        self, image_path: "Path", evidence: "Evidence", case=None,
        request_scope: str = "scene-crop"
    ) -> "VisualObservation": ...


@runtime_checkable
class ReasoningFeedbackProvider(Protocol):
    def generate_reasoning_feedback(
        self,
        request: "InvestigationReportRequest",
        session: "SessionState",
        case: "CaseData",
        evaluation: "ReasoningEvaluation",
    ) -> "ReasoningFeedback": ...


@runtime_checkable
class SuspectDialogueTransport(Protocol):
    provider: str
    model: str

    def generate_suspect_reply(
        self,
        invocation: "AgentInvocation",
        prompt: list[dict[str, str]],
        intent: "SuspectQuestionIntent",
    ) -> "AgentTransportOutput": ...

