from hanbyeol_v3_game_app import (
    app,
    game,
    hanbyeol_service,
    hanbyeol_transport,
)

from hanbyeol_policy_v3 import (
    HanbyeolHintPolicy,
)

hanbyeol_service.policy = HanbyeolHintPolicy()

game.detective_dialogue = hanbyeol_service


@app.get("/api/hanbyeol-final-status")
def hanbyeol_final_status():

    return {
        "agent": "소년 탐정 한별",
        "support_version": "v3",
        "progressive_hints": True,
        "natural_language_interview_requests": True,
        "visual_memory": True,
        "hint_policy_preserved": True,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
        "model": hanbyeol_service.status(),
    }
