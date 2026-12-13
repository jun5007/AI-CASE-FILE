import enhanced_detective_game_app as previous

from detective_visual_reply import VisualDetectiveService
from enhanced_detective_v2 import EnhancedDetectivePromptBuilder

game = previous.game
app = previous.app
roles = previous.roles

detective_service = VisualDetectiveService(
    transport=roles.detective_transport,
)

detective_service.prompt_builder = (
    EnhancedDetectivePromptBuilder()
)

game.detective_dialogue = detective_service


@app.get("/api/visual-detective-status")
def visual_detective_status():

    return {
        "agent": "한별",
        "model": detective_service.transport.model,
        "visual_memory_retrieval": True,
        "separate_visual_observation": True,
        "canonical_grounding_preserved": True,
        "visual_authority": "unverified",
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    }
