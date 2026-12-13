from final_release_game_app import (
    app,
    game,
    final_case,
)

import os

from hybrid_persona_final import (
    ReleaseHybridPersonaTransport,
)

from pathlib import Path


KEY_FILE = Path(
    os.environ["AI_CASE_QWEN_API_KEY_FILE"]
)

service = game.suspect_dialogue

hybrid_transport = ReleaseHybridPersonaTransport(
    service.transport,
    KEY_FILE,
)

service.transport = hybrid_transport

# Evaluation records must not grow indefinitely
# during normal gameplay.

from collections import deque

hybrid_transport.records = deque(
    maxlen=256
)


@app.get("/api/ultimate-release-status")
def ultimate_release_status():

    return {
        "release": "AI-CASE-FILE-3-ULTIMATE",
        "status": "READY",
        "base_model": "Qwen3-8B-Q4_K_M.gguf",
        "finetuning": "QLoRA-V2",
        "persona": "Hybrid-Persona-Final-R1",
        "social_actor_lora_scale": 0.0,
        "grounded_lora_scale": 1.0,
        "dynamic_emotion": True,
        "conversation_memory": True,
        "rag": True,
        "embedding": "Qwen3-Embedding-0.6B",
        "vlm": "Qwen3-VL-2B-Instruct",
        "hanbyeol": True,
        "ai_judge": True,
        "hidden_evidence_guard": True,
        "unverified_cctv_guard": True,
        "additional_training": False,
    }
