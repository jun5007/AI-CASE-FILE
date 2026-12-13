"""Prepare original datasets for independent QLoRA reproduction."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODEL = "Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"

VERSIONS = {
    "v1": {
        "destination": "private/persona_sft_v2/tokenized_8b_v1",
        "trainer": "training/v1/train_qwen3_8b_persona.py",
        "steps": 48,
        "splits": {
            "train": (96, "3cecc639aab5c611036e606eb67353a2e94032d6555b63bd7ca63203b597c2b4"),
            "dev": (24, "996b2c2d8515bac3945319786fd2ba64dbee458c0a1e644ad4e4e59ea15bdf5a"),
            "test": (24, "7eb44c7bb3059a7e57d22352a0481c0dae6c97a8007119c623b79cf908cdbecc")
        }
    },
    "v2": {
        "destination": "private/persona_sft_v3/tokenized_pilot_v2",
        "trainer": "training/v2/train_qwen3_8b_persona_v2_r1.py",
        "steps": 80,
        "splits": {
            "train": (159, "7d95e586d11bf7ee246c0914a5565252979396af6496e47760444fa75695624b"),
            "dev": (27, "aa3e9ad4d6a2a0a21b683aa8370831b7bb97f85950bd48d1eb0b1e07ac1fba4b")
        }
    },
    "v3": {
        "destination": "private/corpus_expansion_v3/tokenized_korean_fast_384_r1",
        "trainer": "training/v3/train_v3_fast.py",
        "steps": 250,
        "splits": {
            "train": (1000, "eed2612806df211f250822fac8489715ec371993f02d7dda9b2cf792150be63d"),
            "dev": (200, "5b1d923a976cbe4297dfde3b516b920ff32769620a7465390905a12a3c731683")
        }
    }
}


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)

    return h.hexdigest()


def copy_verified(src, dst):

    if not src.is_file():
        raise RuntimeError("Missing: " + str(src))

    dst.parent.mkdir(parents=True, exist_ok=True)

    if dst.exists():
        if sha256(src) != sha256(dst):
            raise RuntimeError("Existing file mismatch: " + str(dst))
        return

    shutil.copy2(src, dst)

    assert sha256(src) == sha256(dst)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--training-root", type=Path, required=True
    )

    parser.add_argument(
        "--v3-tokenized", type=Path
    )

    parser.add_argument(
        "--metadata-only", action="store_true",
        help="Allow data preflight without model weights"
    )

    args = parser.parse_args()

    target = args.training_root.resolve()

    if target.is_relative_to(ROOT.parent):
        raise SystemExit(
            "Training directory must be outside repository."
        )

    target.mkdir(parents=True, exist_ok=True)

    model = target / "private/models" / MODEL

    if args.metadata_only:

        source = ROOT / "models/base_metadata" / MODEL

        for p in source.iterdir():
            if p.is_file():
                copy_verified(p, model / p.name)

    else:

        for i in range(1, 6):

            shard = model / (
                f"model-{i:05d}-of-00005.safetensors"
            )

            if not shard.is_file():
                raise RuntimeError(
                    "Training model unavailable: " + str(shard)
                )

    passed = 0

    for version, config in VERSIONS.items():

        print("\n===== PREPARE", version.upper(), "=====",
              flush=True)

        if version == "v3":

            if args.v3_tokenized is None:
                print("SKIPPED: Authorized V3 data not supplied")
                continue

            source = args.v3_tokenized.resolve()

        else:

            source = ROOT / "datasets" / (version + "_tokenized")

        destination = target / config["destination"]

        for split, (count, digest) in config["splits"].items():

            name = split + ".jsonl"

            p = source / name

            if sha256(p) != digest:
                raise RuntimeError("Dataset hash mismatch: " + name)

            with p.open(encoding="utf-8") as f:
                rows = [
                    json.loads(line)
                    for line in f
                    if line.strip()
                ]

            assert len(rows) == count

            copy_verified(p, destination / name)

            print("PASS:", version, split, count, flush=True)

            passed += 1

        if version in {"v1", "v2"}:

            copy_verified(
                source / "manifest.json",
                destination / "manifest.json"
            )

        trainer = ROOT / config["trainer"]

        copy_verified(
            trainer,
            target / config["trainer"]
        )

        compile(
            trainer.read_text(encoding="utf-8-sig"),
            str(trainer), "exec"
        )

        print("Trainer syntax: PASS", flush=True)

        if version in {"v1", "v2"}:

            env = os.environ.copy()
            env["AI_CASE_PROJECT_ROOT"] = str(target)

            subprocess.run(
                [
                    sys.executable,
                    str(target / config["trainer"]),
                    "--mode", "preflight"
                ],
                env=env,
                cwd=target,
                check=True
            )

        else:

            print("V3 SHA256 and row counts: PASS")
            print("V3 training entry point intentionally not executed.")

    print("\n===== TRAINING PREPARATION RESULT =====")

    print("Verified dataset files:", passed)
    print("Training root:", target)
    print("Model weights loaded: NO")
    print("Training performed: NO")
    print("Authorization records generated: NO")
    print("TRAINING DATA PREPARATION: PASS")


if __name__ == "__main__":
    main()
