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

from resident_vlm_client import get_default_client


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
            "resident_worker": get_default_client().status(),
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

        started = time.monotonic()
        self.scene_calls += 1

        # The shared worker applies the same V4 scene prompt and output
        # contract while reusing the already-loaded Qwen3-VL model.
        raw = get_default_client().run_worker(
            image_bytes=image_bytes,
            mime_type=mime_type,
            scope="scene",
        )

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
