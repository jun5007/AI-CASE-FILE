from __future__ import annotations

import os

from pathlib import Path

from final_browser_game_app import (
    app,
)

import final_integrated_game_app as integration

from persona_v2_transport import (
    PersonaV2Transport,
)

from validated_persona_v5 import (
    ValidatedPersonaTransport,
)

from suspect_knowledge_boundary import (
    KnowledgeBoundPersonaPromptBuilder,
)

from suspect_memory_improvement import (
    MemoryAwareSuspectService,
)


game = integration.game

ROOT = Path(__file__).resolve().parents[2]


def resolve_model_key():

    proc = Path("/proc/2787298")

    if not proc.is_dir():
        raise RuntimeError(
            "Verified model process unavailable"
        )

    if proc.stat().st_uid != os.getuid():
        raise RuntimeError(
            "Unexpected model process owner"
        )

    runtime = ROOT / (
        "private/llama_runtime/"
        "build_cuda/bin/llama-server"
    )

    if (proc / "exe").resolve() != runtime.resolve():
        raise RuntimeError(
            "Unexpected model runtime"
        )

    args = [
        os.fsdecode(item)
        for item in
        (proc / "cmdline").read_bytes().split(b"\0")
        if item
    ]

    if args[args.index("--port") + 1] != "8767":
        raise RuntimeError(
            "Unexpected model port"
        )

    key_path = Path(
        args[args.index("--api-key-file") + 1]
    )

    if not key_path.is_absolute():
        key_path = (proc / "cwd").resolve() / key_path

    key_path = key_path.resolve()

    if not key_path.is_relative_to(ROOT):
        raise RuntimeError(
            "Key path outside project"
        )

    if not key_path.is_file():
        raise RuntimeError(
            "Model key unavailable"
        )

    return key_path


v2_transport = PersonaV2Transport(
    key_path=resolve_model_key(),
    port=8767,
)

v2_transport.verify_server()

validated_transport = ValidatedPersonaTransport(
    v2_transport
)

suspect_service = MemoryAwareSuspectService(
    transport=validated_transport
)

suspect_service.prompt_builder = (
    KnowledgeBoundPersonaPromptBuilder(
        game,
        integration.adaptive_rag,
        integration.visual_retriever,
    )
)

# Replace only the suspect service inside this
# newly imported application process.
game.suspect_dialogue = suspect_service


@app.get("/api/persona-v5-status")
def persona_v5_status():

    return {
        "persona_version": "v5",
        "adapter_version": "v2",
        "structured_alibi": True,
        "dialogue_validation": True,
        "knowledge_boundary": True,
        "rag_enabled": True,
        "memory_enabled": True,
        "visual_context_enabled": True,
        "model": validated_transport.public_status(),
    }
