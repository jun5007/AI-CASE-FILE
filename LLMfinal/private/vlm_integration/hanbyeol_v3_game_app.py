from __future__ import annotations

import json

from story_v2_game_app import (
    app,
    game,
)

from final_roles_game_app import (
    detective_transport,
)

from detective_visual_reply import (
    VisualDetectiveService,
)

from enhanced_detective_v2 import (
    EnhancedDetectivePromptBuilder,
)

from ai_case_file.detective_dialogue import (
    DetectiveTransportOutput,
)

from hanbyeol_support_v3 import (
    BLOCKED_INTENTS,
    build_support_context,
    strengthen_hanbyeol_prompt,
)


class HanbyeolV3PromptBuilder(
    EnhancedDetectivePromptBuilder
):

    def build(
        self,
        invocation,
        decision,
        *,
        authorized_hint_seed,
        public_facts=None,
    ):

        messages = super().build(
            invocation,
            decision,
            authorized_hint_seed=authorized_hint_seed,
            public_facts=public_facts,
        )

        discovered = [
            row["id"]
            for row in invocation.public_evidence
        ]

        payload = json.loads(
            messages[0]["content"]
        )

        payload = strengthen_hanbyeol_prompt(
            payload,
            invocation.user_message,
            discovered,
            hint_authorized=decision.allow_hint,
            blocked=decision.intent in BLOCKED_INTENTS,
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        diagnostics = dict(
            getattr(self, "last_diagnostics", {})
        )

        diagnostics["canonical_fact_ids"] = [
            row["fact_id"]
            for row in payload.get(
                "allowed_evidence_facts", []
            )
        ]

        diagnostics["support_version"] = "v3"

        diagnostics["support_context"] = (
            payload.get("investigation_support_v3")
        )

        self.last_diagnostics = diagnostics

        return messages


class HanbyeolV3Transport:

    def __init__(self, base_transport):

        self.base_transport = base_transport

        self.provider = base_transport.provider
        self.model = base_transport.model

        self.hint_calls = 0
        self.llm_calls = 0

    def public_status(self):

        return {
            **self.base_transport.public_status(),
            "support_version": "v3",
            "policy_hint_calls": self.hint_calls,
            "llm_completed_calls": self.llm_calls,
        }

    def generate_detective_reply(
        self,
        invocation,
        prompt,
        decision,
    ):

        discovered = [
            row["id"]
            for row in invocation.public_evidence
        ]

        context = build_support_context(
            discovered,
            invocation.user_message,
            hint_authorized=decision.allow_hint,
            blocked=decision.intent in BLOCKED_INTENTS,
        )

        if (
            context is not None
            and decision.allow_hint
        ):

            suggestions = context[
                "interview_suggestions"
            ]

            if suggestions:

                reply = (
                    "이런 질문을 해보면 좋겠어요.\n"
                    + "\n".join(
                        f"{i}. {question}"
                        for i, question in enumerate(
                            suggestions, 1
                        )
                    )
                )

            else:

                reply = context["hint_seed"]

            self.hint_calls += 1

            return DetectiveTransportOutput(
                reply=reply,
                evidence_ids=[],
                fact_ids=[],
                provider="rules",
                model="hanbyeol-support-policy-v3",
                mode="rules",
                diagnostics={
                    "support_version": "v3",
                    "progress_stage": context[
                        "progress_stage"
                    ],
                    "hint_source": "server_policy",
                    "actual_model": False,
                    "interview_suggestion_count": len(
                        suggestions
                    ),
                    "can_unlock_evidence": False,
                    "can_affect_verdict": False,
                },
            )

        output = (
            self.base_transport
            .generate_detective_reply(
                invocation,
                prompt,
                decision,
            )
        )

        # A generated fact selection must remain inside
        # the narrowed prompt context.

        payload = json.loads(
            prompt[0]["content"]
        )

        allowed_fact_ids = {
            row["fact_id"]
            for row in payload.get(
                "allowed_evidence_facts", []
            )
        }

        if not set(
            output.fact_ids
        ).issubset(allowed_fact_ids):

            raise ValueError(
                "detective selected facts "
                "outside the scoped context"
            )

        self.llm_calls += 1

        return output


hanbyeol_transport = HanbyeolV3Transport(
    detective_transport
)

hanbyeol_service = VisualDetectiveService(
    transport=hanbyeol_transport,
)

hanbyeol_service.prompt_builder = (
    HanbyeolV3PromptBuilder()
)

game.detective_dialogue = hanbyeol_service


@app.get("/api/hanbyeol-v3-status")
def hanbyeol_v3_status():

    return {
        "agent": "소년 탐정 한별",
        "support_version": "v3",
        "progressive_hints": True,
        "interview_suggestions": True,
        "scoped_evidence_context": True,
        "hint_policy_preserved": True,
        "visual_memory_preserved": True,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
        "model": hanbyeol_service.status(),
    }
