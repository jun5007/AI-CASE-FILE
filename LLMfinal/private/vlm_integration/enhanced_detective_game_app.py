import public_judge_game_app as previous

from enhanced_detective_v2 import (
    EnhancedDetectivePromptBuilder,
    EnhancedDetectiveService,
)

game = previous.game
app = previous.app
roles = previous.roles

detective_service = EnhancedDetectiveService(
    transport=roles.detective_transport,
)

detective_service.prompt_builder = (
    EnhancedDetectivePromptBuilder()
)

game.detective_dialogue = detective_service


@app.get("/api/enhanced-detective-status")
def enhanced_detective_status():

    return {
        "agent": "한별",
        "model": detective_service.transport.model,
        "persona_version": "v2",
        "adaptive_rag": True,
        "visual_memory_context": True,
        "interpretation_limits": True,
        "canonical_grounding_preserved": True,
        "hint_policy_preserved": True,
        "verdict_authority": False,
    }
