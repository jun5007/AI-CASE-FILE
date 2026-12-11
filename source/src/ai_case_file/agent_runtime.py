from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .case_v2 import CaseV2Bundle
from .models import SessionState


AgentRole = Literal["detective", "suspect", "judge"]


class AgentAccessDenied(ValueError):
    pass


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AgentInvocation(BaseModel):
    session_id: str
    case_id: str
    agent_id: str
    agent_role: AgentRole
    user_message: str
    accessible_case_info: dict
    memory: list[ConversationTurn]
    public_evidence: list[dict[str, str]]
    allowed_actions: list[str]
    provider: str
    model: str


DETECTIVE_ID = "detective-hanbyeol"
JUDGE_ID = "independent-judge"
DETECTIVE_PUBLIC_PROFILE = {
    "id": DETECTIVE_ID,
    "name": "한별",
    "role": "소년 탐정 조력자",
    "personality": "친근하고 호기심이 많으며 관찰력 있고 차분하고 논리적이다. 사용자의 근거를 먼저 듣고 쉽게 설명한다.",
    "copyright_boundary": "기존 작품의 이름·외형·대사·설정을 사용하지 않는 독창적 인물",
}


class AgentRuntime:
    """Builds least-privilege LLM inputs. It performs no model call itself."""

    def record_turn(
        self,
        session: SessionState,
        agent_id: str,
        role: Literal["user", "assistant"],
        content: str,
    ) -> None:
        session.agent_memories.setdefault(agent_id, []).append(
            ConversationTurn(role=role, content=content).model_dump()
        )

    def memory_for(
        self, session: SessionState, agent_id: str, *, limit: int | None = None
    ) -> list[ConversationTurn]:
        records = session.agent_memories.get(agent_id, [])
        if limit is not None:
            records = records[-limit:]
        return [
            ConversationTurn.model_validate(item)
            for item in records
        ]

    def build_invocation(
        self,
        *,
        session: SessionState,
        bundle: CaseV2Bundle,
        agent_id: str,
        agent_role: AgentRole,
        user_message: str,
        provider: str = "mock",
        model: str = "contract-test-v1",
    ) -> AgentInvocation:
        if session.case_id != bundle.public.id:
            raise AgentAccessDenied("session and case do not match")
        evidence_by_id = bundle.evidence_by_id()
        public_evidence = [
            evidence_by_id[item].model_dump()
            for item in session.discovered_evidence
            if item in evidence_by_id
        ]
        common = {
            "case": {
                "id": bundle.public.id,
                "title": bundle.public.title,
                "briefing": bundle.public.briefing,
            },
            "public_suspects": [item.model_dump() for item in bundle.public.suspects],
        }
        if agent_role == "detective":
            if agent_id != DETECTIVE_ID:
                raise AgentAccessDenied("unknown detective agent")
            accessible = {**common, "profile": DETECTIVE_PUBLIC_PROFILE}
            allowed = ["general_dialogue", "observe_user_reasoning", "answer_public_fact"]
        elif agent_role == "suspect":
            suspect_ids = {item.id for item in bundle.public.suspects}
            if agent_id not in suspect_ids:
                raise AgentAccessDenied("unknown suspect agent")
            # Only this suspect's private knowledge crosses the boundary.
            accessible = {
                **common,
                "suspect_profile": next(
                    item.model_dump()
                    for item in bundle.public.suspects
                    if item.id == agent_id
                ),
                "private_knowledge": bundle.knowledge_for(agent_id).model_dump(),
            }
            allowed = ["answer_as_character", "withhold_by_policy"]
        elif agent_role == "judge":
            if agent_id != JUDGE_ID:
                raise AgentAccessDenied("unknown judge agent")
            if not session.investigation_reports:
                raise AgentAccessDenied("judge is unavailable before final report submission")
            report = session.investigation_reports[-1]
            accessible = {
                **common,
                "submitted_report": report.get("request", {}),
                "python_evaluation": report.get("evaluation", {}),
                "server_verdict": {
                    key: report.get("verdict", {}).get(key)
                    for key in ("solved", "verdict_revealed", "culprit_correct")
                },
            }
            allowed = ["analyze_explanation_quality", "provide_unscored_feedback"]
        else:
            raise AgentAccessDenied(f"unknown agent role: {agent_role}")
        return AgentInvocation(
            session_id=session.id,
            case_id=session.case_id,
            agent_id=agent_id,
            agent_role=agent_role,
            user_message=user_message,
            accessible_case_info=accessible,
            memory=self.memory_for(session, agent_id, limit=12),
            public_evidence=public_evidence,
            allowed_actions=allowed,
            provider=provider,
            model=model,
        )
