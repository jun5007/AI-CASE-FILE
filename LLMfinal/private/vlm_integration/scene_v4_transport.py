from __future__ import annotations

import json
import os
import time
import tempfile
import subprocess

from pathlib import Path

from qwen3_vl_transport_v3 import (
    Qwen3VLTransport,
)

from scene_quality_validator_v4 import (
    validate_scene_quality,
)


ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent

WORKER = BASE / "qwen3_vl_worker_v4.py"
PYTHON = ROOT / ".venv-train/bin/python"

MODEL = (
    ROOT / "private/models/Qwen3-VL-2B-Instruct"
)


class SceneV4Transport(Qwen3VLTransport):

    def __init__(self):

        self.scene_calls = 0
        self.accepted_calls = 0

    def public_status(self):

        return {
            **super().public_status(),
            "ready": (
                WORKER.is_file()
                and PYTHON.is_file()
                and (MODEL / "config.json").is_file()
            ),
            "scene_worker": "v4",
            "quality_validator": "v4",
            "actual_model": self.accepted_calls > 0,
            "scene_calls": self.scene_calls,
            "accepted_calls": self.accepted_calls,
            "verified_evidence": False,
        }

    def run_worker(
        self,
        image_bytes,
        mime_type,
        scope,
        *,
        worker_path=None,
    ):

        if scope != "scene":
            raise ValueError("Scene-only transport")

        if worker_path is not None:
            raise ValueError("Worker override forbidden")

        if mime_type not in {
            "image/png",
            "image/jpeg",
        }:
            raise ValueError("Unsupported image format")

        if not image_bytes:
            raise ValueError("Empty image")

        if len(image_bytes) > 10 * 1024**2:
            raise ValueError("Image too large")

        suffix = (
            ".png"
            if mime_type == "image/png"
            else ".jpg"
        )

        env = os.environ.copy()

        env.update({
            "PYTHONPATH": str(
                ROOT / "private/vlm_runtime_deps"
            ),
            "HF_HOME": str(
                ROOT / "private/hf_home"
            ),
            "XDG_CACHE_HOME": str(
                ROOT / "private/cache"
            ),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "CUDA_VISIBLE_DEVICES": "0",
        })

        started = time.monotonic()

        self.scene_calls += 1

        with tempfile.TemporaryDirectory(
            prefix="scene_v4_request_",
            dir=BASE,
        ) as temp:

            image = Path(temp) / ("input" + suffix)

            image.write_bytes(image_bytes)

            process = subprocess.run(
                [
                    str(PYTHON),
                    str(WORKER),
                    "--image", str(image),
                    "--scope", "scene",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )

            if process.returncode != 0:
                raise RuntimeError(
                    "Scene VLM failed or safety blocked"
                )

            raw = json.loads(process.stdout)

        validation = validate_scene_quality(raw)

        if validation["status"] == (
            "ACCEPTED_UNVERIFIED"
        ):
            self.accepted_calls += 1

        return {
            "raw": raw,
            "validation": validation,
            "latency_ms": round(
                (time.monotonic() - started) * 1000
            ),
        }

    def to_transport_output(self, result):

        output = super().to_transport_output(result)

        validation = result["validation"]

        output.diagnostics.update({
            "scene_worker": "v4",
            "quality_version": "v4",
            "quality_filtered": validation.get(
                "quality_filtered", False
            ),
            "accepted_sentence_count": validation.get(
                "accepted_sentence_count", 0
            ),
            "rag_candidate": False,
            "verified_evidence": False,
            "can_unlock_evidence": False,
            "can_affect_verdict": False,
        })

        return output
