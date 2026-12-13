from evidence_grounded_game_app import (
    app,
    game,
    suspect_service,
    v2_transport,
)

from evidence_safe_fallback import (
    EvidenceSafeTransport,
)

safe_transport = EvidenceSafeTransport(
    v2_transport
)

suspect_service.transport = safe_transport

game.suspect_dialogue = suspect_service


@app.get("/api/final-suspect-status")
def final_suspect_status():

    return {
        "persona_version": "v5",
        "adapter_version": "v2",
        "validation_version": "v2",
        "evidence_grounding_version": "v2",
        "safe_evidence_fallback": True,
        "model": safe_transport.public_status(),
    }
