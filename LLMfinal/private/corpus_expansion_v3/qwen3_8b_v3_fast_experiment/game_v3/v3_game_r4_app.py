
import os
from pathlib import Path
from collections import deque

import persona_actor_v3 as v3_actor
import hybrid_persona_v2 as hybrid_v2
import hybrid_persona_final as hybrid_final

from ultimate_release_game_app import (
    app,
    game,
    final_case,
    hybrid_transport,
)

# Process-local actor replacement.
# Existing 8782 process is not modified.

v3_actor.KEY = Path(
    os.environ["AI_CASE_QWEN_API_KEY_FILE"]
).read_text(encoding="utf-8").strip()

assert v3_actor.KEY

registry = v3_actor.api("/lora-adapters")

assert len(registry) == 3
assert all(float(r["scale"]) == 0.0 for r in registry)

assert any(
    r["id"] == 2
    and Path(r["path"]).name
        == "qwen3-8b-persona-lora-v3-f16.gguf"
    for r in registry
)

hybrid_v2.actor = v3_actor
hybrid_final.actor = v3_actor

original_generate = (
    hybrid_transport.generate_suspect_reply
)

def generate_v3(invocation, prompt, intent):

    result = original_generate(
        invocation, prompt, intent
    )

    if (
        result.mode == "generative"
        and "persona-actor-r1" in result.model
    ):
        result = result.model_copy(
            update={
                "model": (
                    "Qwen3-8B-Q4_K_M.gguf"
                    "+persona-lora-v3"
                ),
                "provider": "local_qwen_lora",
            }
        )

    return result

hybrid_transport.generate_suspect_reply = generate_v3

hybrid_transport.records = deque(maxlen=256)

original_status = hybrid_transport.public_status

def status_v3():
    return {
        **original_status(),
        "hybrid_persona": "v3-fast",
        "social_actor_lora_scale": 1.0,
        "social_actor_adapter_id": 2,
        "grounded_lora_scale": 1.0,
        "additional_training": True,
    }

hybrid_transport.public_status = status_v3

@app.get("/api/v3-release-status")
def v3_release_status():

    return {
        "release": "AI-CASE-FILE-3-V3",
        "status": "READY",
        "base_model": "Qwen3-8B-Q4_K_M.gguf",
        "finetuning": "QLoRA-V2+V3-Hybrid",
        "persona": "Hybrid-Persona-V3-Fast",
        "social_adapter_id": 2,
        "social_actor_lora_scale": 1.0,
        "grounded_adapter_id": 1,
        "grounded_lora_scale": 1.0,
        "training_source": "AIHUB_PERSONA_044",
        "training_examples": 1000,
        "validation_examples": 200,
        "optimizer_steps": 250,
        "training_loss": 2.0363439679145814,
        "dynamic_emotion": True,
        "conversation_memory": True,
        "rag": True,
        "vlm": "Qwen3-VL-2B-Instruct",
        "hanbyeol": True,
        "ai_judge": True,
        "additional_training": True,
        "quality_improvement_verified": False,
    }


# V3-R2: broader social question routing.

from social_router_v3 import install

install()

@app.get("/api/v3-routing-status")
def v3_routing_status():
    return {
        "router": "V3-R3",
        "social_adapter": 2,
        "grounded_adapter": 1,
        "factual_priority": True,
        "original_guards_preserved": True,
        "actor_statistics": dict(
            hybrid_transport.stats
        ),
    }


from persona_quality_v3_r3 import (
    install as install_quality,
    install_final_guard,
)

install_quality()
install_final_guard(hybrid_transport)

@app.get("/api/v3-quality-status")
def v3_quality_status():

    return {
        "release": "V3-R3",
        "additional_training": False,
        "social_adapter": 2,
        "grounded_adapter": 1,
        "confession_guard": True,
        "persona_job_guard": True,
        "speaker_role_guard": True,
        "malformed_korean_guard": True,
        "memory_prompt_improved": True,
        "memory_accuracy_verified": False,
        "actor_statistics": dict(
            hybrid_transport.stats
        )
    }


# Exact conversation recall uses actual
# per-session, per-agent memory.

from exact_memory_v3 import install_memory

install_memory(game.suspect_dialogue)

@app.get("/api/v3-memory-status")
def v3_memory_status():

    return {
        "revision": "V3-R3-Memory",
        "exact_first_question": True,
        "exact_previous_question": True,
        "exact_previous_reply": True,
        "memory_scope": "current_session_current_suspect",
        "memory_authority": "conversation_not_evidence",
        "provider": "rules",
        "statistics": dict(
            game.suspect_dialogue.v3_memory_statistics
        ),
    }


from persona_style_v3_r4 import (
    install as install_persona_style,
    EXAMPLES,
)

install_persona_style()

@app.get("/api/v3-persona-status")
def v3_persona_status():

    return {
        "revision": "V3-R4",
        "social_adapter": 2,
        "grounded_adapter": 1,
        "persona_count": len(EXAMPLES),
        "persona_examples": sum(
            len(rows) for rows in EXAMPLES.values()
        ),
        "dynamic_example_selection": True,
        "emotion_behavior_levels": 4,
        "temperature": 0.55,
        "exact_memory_enabled": True,
        "additional_training": False,
        "quality_improvement_verified": False,
        "actor_statistics": dict(
            hybrid_transport.stats
        )
    }
