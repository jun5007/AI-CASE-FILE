import secured_roles_game_app as secured
import final_roles_game_app as roles

from suspect_memory_improvement import (
    MemoryAwarePromptBuilder,
    MemoryAwareSuspectService,
)

game = secured.game
app = secured.app

service = MemoryAwareSuspectService(
    transport=roles.final.suspect_transport,
)

service.configured_provider = "local_qwen_lora"

service.prompt_builder = MemoryAwarePromptBuilder(
    game,
    roles.final.adaptive_rag,
    roles.final.visual_retriever,
)

game.suspect_dialogue = service


@app.get("/api/memory-improvement-status")
def memory_improvement_status():

    return {
        "exact_recall_enabled": True,
        "exact_recall_count": service.exact_recall_count,
        "latest_turn_context_enabled": True,
        "suspect_memory_isolated": True,
        "recall_provider": "rules",
        "general_dialogue_provider": "local_qwen_lora",
        "verdict_security_enabled": True,
    }
