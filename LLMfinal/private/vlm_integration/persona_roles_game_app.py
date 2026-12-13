import memory_roles_game_app as memory_app

from distinct_suspect_personas import (
    DistinctPersonaPromptBuilder,
    PERSONA_STYLES,
)

game = memory_app.game
app = memory_app.app
roles = memory_app.roles

memory_app.service.prompt_builder = (
    DistinctPersonaPromptBuilder(
        game,
        roles.final.adaptive_rag,
        roles.final.visual_retriever,
    )
)


@app.get("/api/persona-improvement-status")
def persona_improvement_status():

    return {
        "distinct_persona_enabled": True,
        "persona_count": len(PERSONA_STYLES),
        "few_shot_examples_per_persona": 3,
        "language": "Korean",
        "provider": "local_qwen_lora",
        "original_case_facts_preserved": True,
        "memory_improvement_enabled": True,
        "verdict_security_enabled": True,
        "raw_english_training": False,
        "additional_training": False,
    }
