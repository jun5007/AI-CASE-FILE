from persona_v5_game_app import (
    app,
    game,
    suspect_service,
    v2_transport,
)

import final_integrated_game_app as integration

from persona_validation_v2 import (
    ImprovedPersonaPromptBuilder,
    ImprovedPersonaTransport,
)

improved_transport = ImprovedPersonaTransport(
    v2_transport
)

suspect_service.transport = improved_transport

suspect_service.prompt_builder = (
    ImprovedPersonaPromptBuilder(
        game,
        integration.adaptive_rag,
        integration.visual_retriever,
    )
)

game.suspect_dialogue = suspect_service


@app.get("/api/persona-improved-status")
def improved_status():

    return {
        "persona_version": "v5",
        "validation_version": "v2",
        "adapter_version": "v2",
        "model": improved_transport.public_status(),
    }
