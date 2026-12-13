
from v3_game_r4_app import app, game

import persona_actor_v3 as actor

from unified_persona_v4 import (
    UnifiedPersonaTransport,
    MODEL,
    SCALES,
)

service = game.suspect_dialogue

previous = service.transport

registry = actor.api("/lora-adapters")

assert {
    row["id"] for row in registry
} == {0, 1, 2}

assert all(
    float(row["scale"]) == 0.0
    for row in registry
)

unified_transport = UnifiedPersonaTransport(
    previous
)

service.transport = unified_transport


@app.get("/api/unified-persona-status")
def unified_persona_status():

    return {
        "release": "AI-CASE-FILE-3-V4-UNIFIED",
        "status": "READY",
        "model": MODEL,
        "adapter_scales": SCALES,
        "unified_generation": True,
        "single_adapter_generation": False,
        "exact_memory_enabled": True,
        "rag_prompt_preserved": True,
        "dynamic_emotion": True,
        "dynamic_fewshot": True,
        "additional_training": False,
        "full_integration_verified": False,
        "statistics": dict(
            unified_transport.stats
        ),
    }
