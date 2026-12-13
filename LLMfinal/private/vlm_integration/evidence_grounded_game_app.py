from persona_v5_improved_game_app import (
    app,
    game,
    suspect_service,
    v2_transport,
)

import final_integrated_game_app as integration

from evidence_grounding_v2 import (
    EvidenceGroundedPromptBuilder,
)

from evidence_grounded_transport import (
    EvidenceGroundedTransport,
)


evidence_transport = EvidenceGroundedTransport(
    v2_transport
)

suspect_service.transport = evidence_transport

suspect_service.prompt_builder = (
    EvidenceGroundedPromptBuilder(
        game,
        integration.adaptive_rag,
        integration.visual_retriever,
    )
)

game.suspect_dialogue = suspect_service


@app.get("/api/evidence-grounded-status")
def evidence_grounded_status():

    return {
        "adapter_version": "v2",
        "persona_version": "v5",
        "validation_version": "v2",
        "evidence_grounding_version": "v2",
        "scoped_adaptive_rag": True,
        "evidence_usage_validation": True,
        "visual_authority": "unverified",
        "model": evidence_transport.public_status(),
    }
