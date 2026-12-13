
from v4_unified_r3_game_app import (
    app,
    game,
    unified_transport
)

from compact_actor_v4_r4 import install

from unified_persona_v4 import SCALES

install()

@app.get("/api/compact-actor-status")
def compact_actor_status():

    return {
        "revision": "V4-R4-Compact-Actor",
        "adapter_scales": SCALES,
        "unified_generation": True,
        "compact_actor_prompt": True,
        "exact_memory_enabled": True,
        "previous_answers_in_prompt": False,
        "additional_training": False,
        "full_integration_verified": False,
        "statistics": dict(
            unified_transport.stats
        ),
        "memory_statistics": dict(
            game.suspect_dialogue.v3_memory_statistics
        )
    }
