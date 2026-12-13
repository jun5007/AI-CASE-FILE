
from v4_unified_game_app import (
    app,
    game,
    unified_transport,
)

from unified_persona_v4_r3 import install

from unified_persona_v4 import SCALES

install()

@app.get("/api/unified-r3-status")
def unified_r3_status():

    return {
        "revision": "V4-Unified-Persona-R3",
        "adapter_scales": SCALES,
        "unified_generation": True,
        "expanded_exact_memory": True,
        "compact_prompt": True,
        "maximum_fewshot_examples": 1,
        "broken_unicode_guard": True,
        "repeat_guard": True,
        "additional_training": False,
        "full_integration_verified": False,
        "statistics": dict(
            unified_transport.stats
        ),
        "memory_statistics": dict(
            game.suspect_dialogue.v3_memory_statistics
        )
    }
