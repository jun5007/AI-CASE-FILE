"""Download and verify the original inference base models."""

import argparse
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODELS = [
    {
        "repository": "Qwen/Qwen3-8B-GGUF",
        "revision": "86e51c53be47cd9d82e0acb3ca6b4faedb51171d",
        "filename": "Qwen3-8B-Q4_K_M.gguf",
        "path": "data/models/qwen3-8b/Qwen3-8B-Q4_K_M.gguf",
        "bytes": 5027783488,
        "sha256": "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785"
    },
    {
        "repository": "Qwen/Qwen3-Embedding-0.6B-GGUF",
        "revision": "d20cf9c16f82914a21dbd9c645f56895fb1d7750",
        "filename": "Qwen3-Embedding-0.6B-Q8_0.gguf",
        "path": "private/models/embeddings/Qwen3-Embedding-0.6B-Q8_0.gguf",
        "bytes": 639150592,
        "sha256": "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"
    },
    {
        "repository": "Qwen/Qwen3-VL-2B-Instruct",
        "revision": "e2378df056d88153dc44616229fa371fcb87e236",
        "filename": "model.safetensors",
        "path": "private/models/Qwen3-VL-2B-Instruct/model.safetensors",
        "bytes": 4255140312,
        "sha256": "7de1838c87a5349b016c26a1c3f7d2bc400a3d485f95ef39a7059ffd734977a0"
    }
]


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def verify(path, model):
    return (
        path.is_file()
        and path.stat().st_size == model["bytes"]
        and sha256(path) == model["sha256"]
    )


def download(model, root):

    target = root / model["path"]
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists():
        if not verify(target, model):
            raise RuntimeError("Existing model mismatch: " + str(target))
        print("EXISTING PASS:", target.name)
        return

    url = (
        "https://huggingface.co/"
        + model["repository"]
        + "/resolve/"
        + model["revision"]
        + "/"
        + model["filename"]
    )

    temporary = target.with_suffix(target.suffix + ".part")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "AI-CASE-FILE-Reproduction"}
    )

    print("DOWNLOADING:", model["filename"], flush=True)

    received = 0
    next_report = 5

    with urllib.request.urlopen(request, timeout=120) as response:
        with temporary.open("wb") as output:

            while True:
                block = response.read(4 * 1024 * 1024)

                if not block:
                    break

                output.write(block)
                received += len(block)

                percent = received * 100 // model["bytes"]

                if percent >= next_report:
                    print(percent, "%", flush=True)
                    next_report = percent + 5

    if not verify(temporary, model):
        raise RuntimeError("Downloaded model hash mismatch")

    temporary.replace(target)
    print("SHA256 PASS:", target.name)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--root", type=Path, default=ROOT
    )

    parser.add_argument(
        "--download", action="store_true"
    )

    args = parser.parse_args()

    root = args.root.resolve()

    print("===== BASE MODEL DOWNLOAD PLAN =====")

    for model in MODELS:
        print(json.dumps(model, indent=2))

    if not args.download:
        print("PLAN ONLY: no model files downloaded.")
        return

    for model in MODELS:
        download(model, root)

    source = (
        ROOT / "models/base_metadata/Qwen3-VL-2B-Instruct"
    )

    target = root / "private/models/Qwen3-VL-2B-Instruct"

    for p in source.iterdir():
        if p.is_file():

            dst = target / p.name

            if dst.exists() and sha256(dst) != sha256(p):
                raise RuntimeError("Metadata mismatch: " + p.name)

            shutil.copy2(p, dst)

    assert all(
        verify(root / m["path"], m)
        for m in MODELS
    )

    print("BASE MODEL SHA256: 3 / 3")
    print("BASE MODEL DOWNLOAD: PASS")


if __name__ == "__main__":
    main()
