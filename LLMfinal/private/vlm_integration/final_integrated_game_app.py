from __future__ import annotations

import os
import json

from pathlib import Path

from finetuned_suspect_transport import (
    FineTunedSuspectTransport,
)

from dense_retriever import (
    LocalEmbeddingClient,
)

from adaptive_rag import (
    AdaptiveRAG,
)

from investigation_memory_api import (
    install_investigation_memory,
)

from investigation_memory import (
    InvestigationMemory,
)

from visual_observation_retriever import (
    VisualObservationRetriever,
)

from augmented_suspect_prompt import (
    AugmentedSuspectPromptBuilder,
)

from ai_case_file.suspect_dialogue import (
    SuspectDialogueService,
)


BASE = Path(__file__).resolve().parent

session_dir = Path(
    os.environ["AI_CASE_SESSION_PERSISTENCE_DIR"]
).resolve()

run = session_dir.parent

assert run.parent == BASE
assert run.name.startswith("browser_test_")
assert session_dir.name == "sessions"

config = json.loads(
    (run / "integration_config.json").read_text()
)

assert Path(
    config["session_directory"]
).resolve() == session_dir

assert Path(
    config["memory_directory"]
).resolve() == run / "investigation_memory"

os.environ["AI_CASE_QWEN_PORT"] = "8767"

os.environ["AI_CASE_QWEN_API_KEY_FILE"] = (
    config["llm_key_path"]
)

import integrated_game_app as integrated

game = integrated.game

app = integrated.app


# 1. Preserve existing canonical investigation engine.
# 2. Persist actual VLM observations separately.

memory_dir = run / "investigation_memory"

memory_api = install_investigation_memory(
    game,
    memory_dir,
)

memory = InvestigationMemory(memory_dir)

visual_retriever = VisualObservationRetriever(
    memory
)


# 3. Canonical evidence retrieval.

embedding_client = LocalEmbeddingClient(
    key_file=Path(
        config["embedding_key_path"]
    ),
    port=8783,
)

adaptive_rag = AdaptiveRAG(
    embedding_client,
    threshold=0.35,
)


# 4. Real Qwen3-8B fine-tuned suspect transport.

suspect_transport = FineTunedSuspectTransport(
    key_path=config["llm_key_path"],
    port=8767,
)

suspect_service = SuspectDialogueService(
    transport=suspect_transport,
)

suspect_service.prompt_builder = (
    AugmentedSuspectPromptBuilder(
        game,
        adaptive_rag,
        visual_retriever,
    )
)

game.suspect_dialogue = suspect_service


# 5. Integration diagnostics.
# Do not report real model usage until verified.

@app.get("/api/integration-status")
def integration_status():

    return {
        "status": "configured",
        "base_model": "Qwen3-8B",
        "suspect_transport": (
            suspect_transport.public_status()
        ),
        "adaptive_rag_configured": True,
        "embedding_port": 8783,
        "embedding_live_verified": False,
        "investigation_memory_configured": True,
        "visual_retrieval_configured": True,
        "vlm_observation_verified_evidence": False,
        "vlm_can_unlock_evidence": False,
        "vlm_can_change_verdict": False,
        "canonical_engine_preserved": True,
    }
