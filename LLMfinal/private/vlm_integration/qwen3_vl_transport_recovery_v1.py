import json
import os
import subprocess
import tempfile
import time

from pathlib import Path

from observation_validator import validate_observation
from resident_vlm_client import get_default_client


ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent

WORKER = BASE / "qwen3_vl_worker_v3_headroom6000_mkyhg369.py"
PYTHON = ROOT / ".venv-train/bin/python"
MODEL = ROOT / "private/models/Qwen3-VL-2B-Instruct"


class Qwen3VLTransport:

    provider = "local_qwen_vl"
    model = "Qwen3-VL-2B-Instruct"

    def public_status(self):
        ready = (
            WORKER.is_file()
            and PYTHON.is_file()
            and (MODEL / "config.json").is_file()
        )

        return {
            "provider": "local_qwen_vl",
            "model": "Qwen3-VL-2B-Instruct",
            "ready": ready,
            "mode": "configured",
            "actual_model": False,
            "resident_worker": get_default_client().status(),
        }

    def run_worker(
        self, image_bytes, mime_type, scope,
        *, worker_path=None
    ):
        worker_path = (
            WORKER if worker_path is None
            else Path(worker_path).resolve()
        )

        ocr_worker = (
            BASE / "qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py"
        ).resolve()

        allowed_workers = {
            WORKER.resolve(),
            ocr_worker,
        }

        if worker_path.resolve() not in allowed_workers:
            raise ValueError("Unregistered VLM worker")

        if not worker_path.is_file():
            raise ValueError("VLM worker unavailable")

        if scope not in {"scene", "evidence"}:
            raise ValueError("Invalid analysis scope")

        if mime_type not in {
            "image/png", "image/jpeg"
        }:
            raise ValueError("Unsupported image format")

        if not image_bytes:
            raise ValueError("Empty image")

        if len(image_bytes) > 10 * 1024**2:
            raise ValueError("Image exceeds size limit")

        start = time.monotonic()

        if worker_path.resolve() == WORKER.resolve():
            # Scene and object observations share one process and one loaded
            # model. The validator and evidence-authority boundary remain
            # in this transport, outside the model worker.
            data = get_default_client().run_worker(
                image_bytes=image_bytes,
                mime_type=mime_type,
                scope=scope,
            )
        else:
            # The OCR adapter is a separate, legacy worker with its own
            # request contract. Keep it isolated from the shared Qwen worker.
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

            with tempfile.TemporaryDirectory(
                prefix="vlm_request_",
                dir=BASE,
            ) as temp:
                image = Path(temp) / ("input" + suffix)
                image.write_bytes(image_bytes)

                result = subprocess.run(
                    [
                        str(PYTHON),
                        str(worker_path),
                        "--image", str(image),
                        "--scope", scope,
                    ],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )

                if result.returncode != 0:
                    raise RuntimeError(
                        "Local OCR worker failed"
                    )

                data = json.loads(result.stdout)

        validation = validate_observation(
            data,
            expected_scope=scope,
        )

        return {
            "raw": data,
            "validation": validation,
            "latency_ms": round(
                (time.monotonic() - start) * 1000
            ),
        }

    def to_transport_output(self, result):
        from ai_case_file.vlm import (
            VisualObjectObservation,
            VisualTransportOutput,
        )

        raw = result["raw"]
        validation = result["validation"]

        if validation["status"] != "ACCEPTED_UNVERIFIED":
            raise ValueError(
                "VLM observation requires review"
            )

        text = validation["observation"].strip()

        if not text:
            raise ValueError("Empty validated observation")

        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        observations = []

        for line in lines:
            if len(line) > 300:
                raise ValueError(
                    "Observation item too long"
                )

            observations.append(
                VisualObjectObservation(
                    object_description=line,
                    visible_features=[],
                    condition="미검증 시각 관찰",
                    visible_text=[],
                    certainty="low",
                )
            )

        if not 1 <= len(observations) <= 6:
            raise ValueError(
                "Invalid observation item count"
            )

        return VisualTransportOutput(
            observations=observations,
            limitations=[
                "AI 이미지 분석 결과이며 확정 증거가 아닙니다.",
                "이미지 인식 및 문자 판독 오류가 발생할 수 있습니다.",
            ],
            provider="local_qwen_vl",
            model="Qwen3-VL-2B-Instruct",
            mode="vlm",
            latency_ms=result["latency_ms"],
            usage_metadata={
                "generated_tokens": int(
                    raw["generated_tokens"]
                )
            },
            finish_reason=raw["finish_reason"],
            diagnostics={
                "validation_status": validation["status"],
                "verified_evidence": False,
                "can_unlock_evidence": False,
                "can_affect_verdict": False,
                "gpu_peak_reserved_mib": raw[
                    "gpu_peak_reserved_mib"
                ],
            },
        )

    def observe_image(
        self,
        *,
        image_bytes,
        mime_type,
        width,
        height,
        prompt,
        request_scope,
    ):
        # 기존 VisualAnalyzer는 클릭한 증거를 전달한다.
        # 전체 현장 전용 호출은 다음 단계에서 추가한다.

        result = self.run_worker(
            image_bytes=image_bytes,
            mime_type=mime_type,
            scope="evidence",
        )

        return self.to_transport_output(result)
