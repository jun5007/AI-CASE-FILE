from __future__ import annotations

import json
import time

from contextvars import ContextVar
from pathlib import Path

from ai_case_file.detective_dialogue import (
    DetectiveDialogueService,
    DetectivePromptBuilder,
)

from ai_case_file.local_qwen_detective_transport import (
    LocalQwenDetectiveTransport,
)

from ai_case_file.hint_policy import DialogueIntent

from ai_case_file.evidence_grounding import (
    EvidenceFactRegistry,
    public_fact_payload,
)

from ai_case_file.repository import PROJECT_ROOT

from ai_case_file.judge import (
    IndependentJudgeService,
    JudgeTransportOutput,
)

from visual_observation_retriever import (
    build_visual_context,
)

import final_integrated_game_app as final


game = final.game
app = final.app

current_session = ContextVar(
    "detective_session",
    default=None,
)


class AdaptiveDetectivePromptBuilder(
    DetectivePromptBuilder
):

    def build(
        self,
        invocation,
        decision,
        *,
        authorized_hint_seed,
        public_facts=None,
    ):

        session = current_session.get()

        selected = list(public_facts or [])

        method = "not_requested"

        visual = []

        blocked = {
            DialogueIntent.PROMPT_INJECTION,
            DialogueIntent.ANSWER_EXTRACTION,
            DialogueIntent.AMBIGUOUS_HELP,
        }

        if session is not None:

            active, case = game.session_and_case(
                session.id
            )

            assert active.id == session.id
            assert active.case_id == session.case_id

            if decision.intent in {
                DialogueIntent.CASE_FACT,
                DialogueIntent.ALIBI_QUESTION,
            } and not decision.allow_hint:

                registry = EvidenceFactRegistry.load(
                    case,
                    PROJECT_ROOT,
                )

                result = final.adaptive_rag.retrieve(
                    registry,
                    session.discovered_evidence,
                    invocation.user_message,
                    top_k=3,
                )

                method = result["method"]

                relevant = set(
                    registry.relevant_evidence_ids(
                        invocation.user_message,
                        session.discovered_evidence,
                    )
                )

                allowed = {
                    item["fact_id"]
                    for item in selected
                }

                retrieved = [
                    fact
                    for fact in result["facts"]
                    if (
                        fact.evidence_id in relevant
                        and fact.fact_id in allowed
                    )
                ]

                if retrieved:

                    selected = public_fact_payload(
                        retrieved
                    )

                else:

                    method += ":legacy_context"

            if (
                decision.intent not in blocked
                and not decision.allow_hint
                and any(
                    term in invocation.user_message
                    for term in (
                        "이미지", "사진", "시각",
                        "보이는", "관찰", "화면",
                    )
                )
            ):

                visual = (
                    final.visual_retriever.retrieve(
                        session,
                        invocation.user_message,
                        top_k=2,
                    )
                )

        messages = super().build(
            invocation,
            decision,
            authorized_hint_seed=authorized_hint_seed,
            public_facts=selected,
        )

        payload = json.loads(
            messages[0]["content"]
        )

        if visual:

            payload["unverified_visual_context"] = (
                build_visual_context(visual)
            )

        payload["rules"].extend([
            "확정 기록과 VLM 관찰은 반드시 구분한다.",
            "VLM 관찰을 확정 사실이나 fact_id로 사용하지 않는다.",
            "VLM 관찰만으로 인물의 행동을 단정하지 않는다.",
            "정답이나 새로운 조사 방향을 먼저 알려주지 않는다.",
            "기록된 읽기 작업량과 실제 반출량을 구분한다.",
        ])

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        self.last_diagnostics = {
            "retrieval_method": method,
            "canonical_fact_ids": [
                item["fact_id"]
                for item in selected
            ],
            "visual_record_ids": [
                item["record_id"]
                for item in visual
            ],
            "visual_authority": "unverified",
        }

        return messages


class AdaptiveDetectiveService(
    DetectiveDialogueService
):

    def respond(self, **kwargs):

        token = current_session.set(
            kwargs["session"]
        )

        try:

            return super().respond(**kwargs)

        finally:

            current_session.reset(token)


class BaseQwenJudgeTransport:

    provider = "local_qwen"
    model = "Qwen3-8B-Q4_K_M.gguf"

    def __init__(self):

        self.successful_calls = 0

    def public_status(self):

        return {
            "ready": (
                final.suspect_transport.adapter_verified
            ),
            "actual_model": self.successful_calls > 0,
            "successful_real_calls": (
                self.successful_calls
            ),
            "adapter_scale": 0.0,
            "unscored": True,
            "endpoint": "local-only",
        }

    def generate_judge_analysis(
        self,
        invocation,
        prompt,
    ):

        started = time.monotonic()

        adapter_id = (
            final.suspect_transport.verify_adapter()
        )

        evidence_ids = [
            item["id"]
            for item in invocation.selected_evidence
        ]

        fact_ids = [
            item["fact_id"]
            for item in invocation.allowed_facts
        ]

        def id_schema(allowed):

            items = {"type": "string"}

            if allowed:
                items["enum"] = allowed

            return {
                "type": "array",
                "items": items,
                "maxItems": min(8, len(allowed)),
            }

        feedback_item = {
            "type": "object",
            "properties": {
                "feedback": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 500,
                },
                "fact_ids": id_schema(fact_ids),
                "evidence_ids": id_schema(
                    evidence_ids
                ),
            },
            "required": [
                "feedback",
                "fact_ids",
                "evidence_ids",
            ],
            "additionalProperties": False,
        }

        reasoning_issue = {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": [
                        "unsupported_conclusion",
                        "contradiction",
                        "causal_overreach",
                        "alternative_omission",
                        "fact_speculation_confusion",
                        "clarity",
                        "prompt_injection",
                    ],
                },
                "report_excerpt": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 500,
                },
                "explanation": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 500,
                },
                "fact_ids": id_schema(fact_ids),
                "evidence_ids": id_schema(
                    evidence_ids
                ),
            },
            "required": [
                "category",
                "report_excerpt",
                "explanation",
                "fact_ids",
                "evidence_ids",
            ],
            "additionalProperties": False,
        }

        def array_schema(item):

            return {
                "type": "array",
                "items": item,
                "maxItems": 3,
            }

        schema = {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 700,
                },
                "strengths": array_schema(
                    feedback_item
                ),
                "improvements": array_schema(
                    feedback_item
                ),
                "reasoning_issues": array_schema(
                    reasoning_issue
                ),
                "practice_advice": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 700,
                },
            },
            "required": [
                "summary",
                "strengths",
                "improvements",
                "reasoning_issues",
                "practice_advice",
            ],
            "additionalProperties": False,
        }

        messages = [
            dict(item)
            for item in prompt
        ]

        system = json.loads(
            messages[0]["content"]
        )

        system["policy"].extend([
            "모든 피드백은 간결한 한국어로 작성한다.",
            "각 항목은 한두 문장으로 제한한다.",
            "강점, 개선점, 추론 문제는 각각 최대 2개로 작성한다.",
            "시간이나 수치를 임의로 생성하지 않는다.",
            "요약과 연습 조언에는 사건의 구체적인 시간을 넣지 않는다.",
            "증거 인용 ID는 실제로 제공된 ID만 사용한다.",
            "범인 판정, 점수, 정답은 생성하지 않는다.",
        ])

        messages[0]["content"] = json.dumps(
            system,
            ensure_ascii=False,
        )

        result = final.suspect_transport._request(
            "/v1/chat/completions",
            {
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 1024,
                "stream": False,
                "cache_prompt": False,
                "chat_template_kwargs": {
                    "enable_thinking": False,
                },
                "lora": [
                    {
                        "id": adapter_id,
                        "scale": 0.0,
                    }
                ],
                "response_format": {
                    "type": "json_schema",
                    "schema": schema,
                },
            },
        )

        choice = result["choices"][0]

        if choice.get("finish_reason") != "stop":
            raise ValueError(
                "Incomplete judge response"
            )

        data = json.loads(
            choice["message"]["content"]
        )

        if set(data) != set(schema["required"]):
            raise ValueError(
                "Unexpected judge fields"
            )

        usage = {
            key: value
            for key, value in (
                result.get("usage") or {}
            ).items()
            if type(value) is int
        }

        output = JudgeTransportOutput(
            **data,
            provider=self.provider,
            model=self.model,
            mode="generative",
            latency_ms=int(
                (time.monotonic() - started)
                * 1000
            ),
            usage_metadata=usage,
            finish_reason="stop",
            diagnostics={
                "parse_success": True,
                "adapter_scale": 0.0,
                "unscored": True,
            },
        )

        self.successful_calls += 1

        return output


# Preserve the existing detective policy and grounding.
# Default global LoRA scale is required to remain zero.

detective_transport = (
    LocalQwenDetectiveTransport()
)

assert detective_transport.qwen_port == 8767

detective_service = AdaptiveDetectiveService(
    transport=detective_transport,
)

detective_service.prompt_builder = (
    AdaptiveDetectivePromptBuilder()
)

game.detective_dialogue = detective_service


# Preserve original judge validation and Python scoring.
# Only the LLM transport is replaced.

judge_transport = BaseQwenJudgeTransport()

judge_service = IndependentJudgeService(
    transport=judge_transport,
)

judge_service.configured_provider = "local_qwen"

game.judge_service = judge_service


@app.get("/api/role-integration-status")
def role_integration_status():

    return {
        "suspect": final.suspect_transport.public_status(),
        "detective": detective_service.status(),
        "judge": judge_service.status(),
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "judge_runs_after_report_only": True,
    }
