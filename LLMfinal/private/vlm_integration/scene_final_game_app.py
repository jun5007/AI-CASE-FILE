import vision_roles_game_app as previous
import integrated_game_app as original

game = previous.game
app = previous.app
roles = previous.roles

vision_transport = previous.vision_transport
old_transport = original.transport

if old_transport is vision_transport:
    raise RuntimeError("Unexpected identical transport")

# Redirect the transport captured by the existing
# scene endpoint without registering duplicate routes.

old_transport.run_worker = vision_transport.run_worker
old_transport.to_transport_output = (
    vision_transport.to_transport_output
)

# Preserve the existing memory wrapper and clear
# only this isolated process's scene cache.

original.scene_state["cache"].clear()


@app.get("/api/final-scene-routing-status")
def final_scene_routing_status():

    return {
        "scene_worker": "v3",
        "object_worker": "v3",
        "record_ocr_worker": "v2",
        "scene_transport_redirected": (
            old_transport.run_worker.__self__
            is vision_transport
        ),
        "existing_scene_api_preserved": True,
        "memory_wrapper_preserved": True,
        "verified_evidence": False,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    }
