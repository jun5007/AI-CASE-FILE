"""Prepare an isolated runtime without changing historical source files."""

import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_ROOT = "/data/REDACTED/AI-CASE-FILE"

GAME = (
    "private/corpus_expansion_v3/"
    "qwen3_8b_v3_fast_experiment/game_v3"
)

ADAPTERS = [
    (
        "models/v1/qwen3-8b-persona-lora-f16.gguf",
        "private/persona_sft_v2/"
        "adapter_conversion_BHNV70lS/"
        "qwen3-8b-persona-lora-f16.gguf",
        "56d53202764c3050d90cd034bdf69b4193adda80fce4b8879dbe90b900299c88"
    ),
    (
        "models/v2/qwen3-8b-persona-lora-v2-f16.gguf",
        "private/persona_sft_v3/"
        "adapter_conversion_v2_5dql9m6p/"
        "qwen3-8b-persona-lora-v2-f16.gguf",
        "44d3c724a978976aaa7029eed4ec4fb044a46ad65afb4411fc313209a3055d9e"
    ),
    (
        "models/v3/qwen3-8b-persona-lora-v3-f16.gguf",
        "private/corpus_expansion_v3/"
        "qwen3_8b_v3_fast_experiment/"
        "adapter_conversion_v3/"
        "qwen3-8b-persona-lora-v3-f16.gguf",
        "f7ec93ef002ef50f22f7a4e0bcf0d325b409ebed159916dd33cb7ef3b684ad86"
    )
]


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--runtime-root", type=Path, required=True
    )

    args = parser.parse_args()
    target = args.runtime_root.resolve()

    if target == ROOT or target.is_relative_to(ROOT.parent):
        raise SystemExit(
            "Runtime must be outside the Git repository."
        )

    if target.exists():
        raise SystemExit(
            "Use a new runtime directory."
        )

    target.mkdir(parents=True)

    print("===== COPY TRACKED SOURCE =====")

    tracked = subprocess.check_output(
        ["git", "-C", str(ROOT), "ls-files", "-z"]
    ).decode("utf-8").split("\0")

    copied = 0

    for name in tracked:

        if not name.startswith(("source/", "private/")):
            continue

        src = ROOT / name

        if not src.is_file():
            raise RuntimeError("Missing tracked file: " + name)

        copy_file(src, target / name)
        copied += 1

    print("Source files copied:", copied)

    print("\n===== INSTALL ORIGINAL GGUF ADAPTERS =====")

    for source, destination, expected in ADAPTERS:

        src = ROOT / source

        if sha256(src) != expected:
            raise RuntimeError(
                "Adapter hash mismatch: " + source
            )

        dst = target / destination
        copy_file(src, dst)

        assert sha256(dst) == expected

        print("PASS:", dst.name)

    print("\n===== PATCH RUNTIME WRAPPER ONLY =====")

    wrapper = target / GAME / "persona_v5_game_app.py"

    text = wrapper.read_text(encoding="utf-8-sig")

    if OLD_ROOT not in text:
        raise RuntimeError("Expected original path missing")

    if "'" in target.as_posix():
        raise RuntimeError("Unsupported quote in runtime path")

    count = text.count(OLD_ROOT)

    text = text.replace(
        OLD_ROOT, target.as_posix()
    )

    compile(text, str(wrapper), "exec")

    wrapper.write_text(text, encoding="utf-8")

    print("Wrapper path replacements:", count)

    print("\n===== CREATE LOCAL AUTHENTICATION =====")

    run = (
        target / "private/vlm_integration"
        / "browser_test_reproduction"
    )

    sessions = run / "sessions"
    memory = run / "investigation_memory"

    sessions.mkdir(parents=True)
    memory.mkdir(parents=True)

    llm_key = target / "private/llama_api_key.txt"
    embedding_key = run / "embedding_api.key"

    for p in [llm_key, embedding_key]:

        p.write_text(
            secrets.token_hex(32) + "\n",
            encoding="utf-8"
        )

        p.chmod(0o600)

    config = {
        "embedding_key_path": str(embedding_key),
        "embedding_port": 8783,
        "llm_key_path": str(llm_key),
        "llm_port": 8767,
        "memory_directory": str(memory),
        "session_directory": str(sessions)
    }

    (run / "integration_config.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8"
    )

    print("Authentication files generated: 2")
    print("Integration configuration: PASS")

    print("\n===== CHECK REQUIRED SOURCE FILES =====")

    required = [
        GAME + "/v4_final_recovery_game_app.py",
        GAME + "/final_runtime_recovery_v1.py",
        GAME + "/persona_v5_game_app.py",
        "private/vlm_integration/final_integrated_game_app.py",
        "private/vlm_integration/integrated_game_app.py",
        "private/vlm_integration/qwen3_vl_worker_v4_headroom6000_wha6ygx6.py",
        "private/vlm_integration/qwen3_vl_worker_v3_headroom6000_mkyhg369.py",
        "private/vlm_integration/qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py",
        "source/src/ai_case_file/main.py"
    ]

    for name in required:

        if not (target / name).is_file():
            raise RuntimeError("Missing: " + name)

        print("PASS:", name)

    print("\n===== REMAINING HISTORICAL PATH REFERENCES =====")

    remaining = []

    for p in (target / "private").rglob("*.py"):

        if OLD_ROOT in p.read_text(
            encoding="utf-8-sig", errors="replace"
        ):
            remaining.append(
                p.relative_to(target).as_posix()
            )

    for name in remaining:
        print(name)

    print("Remaining files:", len(remaining))

    print("\n===== RUNTIME PREPARATION RESULT =====")
    print("Runtime:", target)
    print("Original source files modified: 0")
    print("GGUF adapters verified: 3 / 3")
    print("Required source files:", len(required), "/", len(required))
    print("RUNTIME FILE PREPARATION: PASS")
    print("GPU runtime execution: NOT TESTED")


if __name__ == "__main__":
    main()
