from hanbyeol_safe_game_app import (
    app,
    game,
    hanbyeol_service,
)

import integrated_game_app as original

from scene_final_game_app import (
    vision_transport,
)

from scene_v4_transport import (
    SceneV4Transport,
)


scene_v4_transport = SceneV4Transport()

# Replace only the transport captured by
# the existing full-scene endpoint.

original.transport.run_worker = (
    scene_v4_transport.run_worker
)

original.transport.to_transport_output = (
    scene_v4_transport.to_transport_output
)

original.scene_state["cache"].clear()

# Do not replace game.vlm.
# Evidence crops and OCR retain their existing transport.


@app.get("/api/final-vlm-status")
def final_vlm_status():

    return {
        "scene_worker": "v4",
        "scene_quality_validator": "v4",
        "object_worker": "v3",
        "record_ocr_worker": "v2",
        "scene_transport": (
            scene_v4_transport.public_status()
        ),
        "scene_endpoint_preserved": True,
        "investigation_memory_preserved": True,
        "verified_evidence": False,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    }
