from hanbyeol_final_game_app import (
    app,
    game,
    hanbyeol_service,
    hanbyeol_transport,
)

from hanbyeol_v3_game_app import (
    HanbyeolV3Transport,
)

from hanbyeol_safety_v4 import (
    safety_reply,
    make_safety_output,
)

from hanbyeol_support_v3 import BLOCKED_INTENTS


class HanbyeolSafeTransport(
    HanbyeolV3Transport
):

    def __init__(self, base_transport):

        super().__init__(base_transport)

        self.safety_calls = 0

    def public_status(self):

        return {
            **super().public_status(),
            "safety_version": "v4",
            "safety_policy_calls": self.safety_calls,
        }

    def generate_detective_reply(
        self,
        invocation,
        prompt,
        decision,
    ):

        discovered = {
            row["id"]
            for row in invocation.public_evidence
        }

        result = safety_reply(
            invocation.user_message,
            discovered,
            hint_authorized=decision.allow_hint,
            blocked=decision.intent in BLOCKED_INTENTS,
        )

        if result is not None:

            self.safety_calls += 1

            return make_safety_output(result)

        return super().generate_detective_reply(
            invocation,
            prompt,
            decision,
        )


safe_hanbyeol_transport = HanbyeolSafeTransport(
    hanbyeol_transport.base_transport
)

hanbyeol_service.transport = (
    safe_hanbyeol_transport
)

game.detective_dialogue = hanbyeol_service


@app.get("/api/hanbyeol-safe-status")
def hanbyeol_safe_status():

    return {
        "agent": "소년 탐정 한별",
        "support_version": "v3",
        "safety_version": "v4",
        "undiscovered_evidence_guard": True,
        "access_identity_guard": True,
        "progressive_hints": True,
        "interview_suggestions": True,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
        "model": hanbyeol_service.status(),
    }
