"""Download the pinned Qwen3-8B training base model."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPOSITORY = "Qwen/Qwen3-8B"
REVISION = "b968826d9c46dd6066d109eabc6255188de91218"
DIRECTORY = "Qwen3-8B-" + REVISION

EXPECTED_SHARDS = {
    "model-00001-of-00005.safetensors": 3996250744,
    "model-00002-of-00005.safetensors": 3993160032,
    "model-00003-of-00005.safetensors": 3959604768,
    "model-00004-of-00005.safetensors": 3187841392,
    "model-00005-of-00005.safetensors": 1244659840,
}


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)

    return h.hexdigest()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--download", action="store_true")

    parser.add_argument(
        "--root", type=Path, default=ROOT
    )

    args = parser.parse_args()

    target = (
        args.root.resolve()
        / "private/models"
        / DIRECTORY
    )

    print("===== TRAINING BASE MODEL PLAN =====")
    print("Repository:", REPOSITORY)
    print("Revision:", REVISION)
    print("Target:", target)

    print("Expected shards:", len(EXPECTED_SHARDS))

    print(
        "Total weight GB:",
        round(sum(EXPECTED_SHARDS.values()) / 10**9, 3)
    )

    if not args.download:
        print("PLAN ONLY: no model files downloaded.")
        return

    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=REPOSITORY,
        revision=REVISION,
        local_dir=str(target),
        allow_patterns=[
            "*.safetensors",
            "*.json",
            "*.txt",
            "*.jinja",
            "LICENSE"
        ]
    )

    print("\n===== VERIFY MODEL SHARDS =====")

    for name, size in EXPECTED_SHARDS.items():

        p = target / name

        if not p.is_file() or p.stat().st_size != size:
            raise RuntimeError("Shard size mismatch: " + name)

        print("SIZE PASS:", name)

    print("\n===== VERIFY ORIGINAL TOKENIZER METADATA =====")

    reference = ROOT / "models/base_metadata" / DIRECTORY

    passed = 0

    for p in sorted(reference.iterdir()):

        if not p.is_file() or p.name == "LICENSE":
            continue

        actual = target / p.name

        if not actual.is_file():
            raise RuntimeError("Missing metadata: " + p.name)

        if sha256(p) != sha256(actual):
            raise RuntimeError("Metadata mismatch: " + p.name)

        passed += 1
        print("SHA256 PASS:", p.name)

    assert passed == 7

    print("Model shard size verification: 5 / 5")
    print("Metadata SHA256 verification: 7 / 7")
    print("TRAINING BASE MODEL DOWNLOAD: PASS")


if __name__ == "__main__":
    main()
