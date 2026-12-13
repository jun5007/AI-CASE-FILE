import persona_roles_game_app as previous

from optimized_suspect_personas import (
    OptimizedPersonaPromptBuilder,
    GroundedPersonaTransport,
)

game = previous.game
app = previous.app
roles = previous.roles

service = previous.memory_app.service

guarded_transport = GroundedPersonaTransport(
    roles.final.suspect_transport
)

service.transport = guarded_transport

service.prompt_builder = (
    OptimizedPersonaPromptBuilder(
        game,
        roles.final.adaptive_rag,
        roles.final.visual_retriever,
    )
)


@app.get("/api/persona-optimization-status")
def persona_optimization_status():

    return {
        "optimized_persona_enabled": True,
        "full_few_shot_answers_removed": True,
        "targeted_grounding_guard": True,
        "maximum_grounding_retries": 1,
        "statistics": dict(
            guarded_transport.stats
        ),
    }
