#!/usr/bin/env python3
"""Run a real Qwen3-VL resident-worker smoke test on a Linux/NVIDIA runtime.

This deliberately tests model loading and inference without starting the game,
the LLM server, the embedding server, or changing any game/session data.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def make_fixture_png(width: int = 640, height: int = 480) -> bytes:
    """Create a harmless synthetic desk/monitor scene without external assets."""
    pixels = bytearray()
    for y in range(height):
        pixels.append(0)  # PNG filter: None
        for x in range(width):
            if y >= 390:
                rgb = (205, 205, 205)  # floor
            elif 280 <= y < 350 and 55 <= x < 590:
                rgb = (150, 105, 72)  # desk top
            elif 350 <= y < 390 and 75 <= x < 105:
                rgb = (90, 70, 55)  # left desk leg
            elif 350 <= y < 390 and 535 <= x < 565:
                rgb = (90, 70, 55)  # right desk leg
            elif 95 <= y < 255 and 230 <= x < 415:
                rgb = (55, 60, 68)  # monitor bezel
            elif 108 <= y < 242 and 243 <= x < 402:
                rgb = (115, 150, 165)  # monitor display
            elif 255 <= y < 278 and 300 <= x < 345:
                rgb = (70, 70, 70)  # monitor stand
            elif 210 <= y < 265 and 120 <= x < 195:
                rgb = (80, 100, 150)  # book
            elif 215 <= y < 270 and 128 <= x < 203:
                rgb = (125, 145, 185)  # second book edge
            else:
                rgb = (232, 232, 228)  # wall
            pixels.extend(rgb)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(bytes(pixels), level=6))
        + png_chunk(b"IEND", b"")
    )


def run_json_command(
    executable: Path,
    code: str,
    environment: dict[str, str],
) -> dict[str, Any]:
    result = subprocess.run(
        [str(executable), "-c", code],
        capture_output=True,
        text=True,
        env=environment,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip()[-2000:]
        raise RuntimeError("PyTorch/CUDA preflight failed: " + detail)
    try:
        payload = json.loads(result.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError("CUDA preflight returned invalid JSON") from exc
    if not payload.get("cuda_available"):
        raise RuntimeError("CUDA is not available in the runtime training environment")
    if payload.get("free_mib", 0) < 6000:
        raise RuntimeError(
            "GPU headroom below 6000 MiB: "
            + str(payload.get("free_mib", 0))
            + " MiB"
        )
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime-root",
        type=Path,
        required=True,
        help="Prepared isolated Linux runtime root.",
    )
    parser.add_argument(
        "--stress-queue",
        action="store_true",
        help="Send concurrent requests to verify bounded queue backpressure.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional JSON report destination. No images or model outputs are saved.",
    )
    args = parser.parse_args()

    root = args.runtime_root.expanduser().resolve()
    vlm_dir = root / "private/vlm_integration"
    python = root / ".venv-train/bin/python"
    model_dir = root / "private/models/Qwen3-VL-2B-Instruct"
    worker = vlm_dir / "qwen3_vl_resident_worker.py"
    lock_path = vlm_dir / "gpu_inference.lock"

    required = {
        "training_python": python,
        "model_config": model_dir / "config.json",
        "model_weights": model_dir / "model.safetensors",
        "resident_worker": worker,
        "VLM runtime dependencies": root / "private/vlm_runtime_deps",
    }
    missing = [name for name, item in required.items() if not item.exists()]
    if missing:
        raise SystemExit("Missing runtime components: " + ", ".join(missing))
    if not python.is_file() or not os.access(python, os.X_OK):
        raise SystemExit("Training Python is not executable: " + str(python))

    if shutil.which("nvidia-smi") is None:
        raise SystemExit("nvidia-smi is unavailable; this test requires Linux/NVIDIA")

    environment = os.environ.copy()
    environment.update({
        "CUDA_VISIBLE_DEVICES": "0",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    })

    print("===== NVIDIA DEVICE PREFLIGHT =====", flush=True)
    nvidia = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        env=environment,
        timeout=15,
        check=False,
    )
    if nvidia.returncode != 0:
        raise SystemExit("nvidia-smi failed: " + nvidia.stderr.strip())
    print(nvidia.stdout.strip(), flush=True)

    cuda = run_json_command(
        python,
        (
            "import json, torch; "
            "available=torch.cuda.is_available(); "
            "free,total=torch.cuda.mem_get_info(0) if available else (0,0); "
            "name=torch.cuda.get_device_name(0) if available else None; "
            "print(json.dumps({'cuda_available':available,"
            "'torch_version':torch.__version__,'device_name':name,"
            "'free_mib':round(free/1024**2),"
            "'total_mib':round(total/1024**2)}))"
        ),
        environment,
    )
    print(json.dumps(cuda, ensure_ascii=False, indent=2), flush=True)

    sys.path.insert(0, str(vlm_dir))
    from resident_vlm_client import ResidentVLMClient, VLMQueueFullError  # noqa: E402
    from observation_validator import validate_observation  # noqa: E402
    from scene_quality_validator_v4 import validate_scene_quality  # noqa: E402

    client = ResidentVLMClient(
        root=root,
        base_dir=vlm_dir,
        python_executable=python,
        worker_path=worker,
        environment=environment,
        queue_capacity=3,
        queue_wait_timeout=2.0,
        startup_timeout=180.0,
        request_timeout=180.0,
    )

    report: dict[str, Any] = {
        "runtime_root": str(root),
        "cuda": cuda,
        "requests": [],
        "queue_stress": None,
        "status_before_shutdown": None,
        "shutdown": None,
        "gpu_worker_lock_released": False,
        "real_gpu_inference": False,
    }

    try:
        image = make_fixture_png()
        started = time.monotonic()

        request_specs = [
            ("scene", "standard", validate_scene_quality),
            ("evidence", "standard", lambda data: validate_observation(
                data, expected_scope="evidence"
            )),
            ("evidence", "ocr_v2", lambda data: validate_observation(
                data, expected_scope="evidence"
            )),
        ]

        worker_pids: set[int] = set()
        for scope, profile, validator in request_specs:
            request_started = time.monotonic()
            raw = client.run_worker(
                image,
                "image/png",
                scope,
                profile=profile,
            )

            if raw.get("actual_model") is not True:
                raise RuntimeError("Worker did not confirm actual model inference")
            if raw.get("verified_evidence") is not False:
                raise RuntimeError("VLM trust boundary was not preserved")
            if raw.get("model") != "Qwen3-VL-2B-Instruct":
                raise RuntimeError("Unexpected VLM model identifier")
            if raw.get("scope") != scope:
                raise RuntimeError("VLM response scope mismatch")
            if not isinstance(raw.get("observation"), str) or not raw["observation"].strip():
                raise RuntimeError("VLM returned an empty observation")

            pid = raw.get("worker_pid")
            if not isinstance(pid, int) or pid <= 0:
                raise RuntimeError("VLM worker PID was not returned")
            worker_pids.add(pid)

            validation = validator(raw)
            report["requests"].append({
                "scope": scope,
                "profile": profile,
                "worker_pid": pid,
                "load_seconds": raw.get("load_seconds"),
                "model_load_seconds": raw.get("model_load_seconds"),
                "inference_seconds": raw.get("inference_seconds"),
                "generated_tokens": raw.get("generated_tokens"),
                "finish_reason": raw.get("finish_reason"),
                "gpu_peak_allocated_mib": raw.get("gpu_peak_allocated_mib"),
                "gpu_peak_reserved_mib": raw.get("gpu_peak_reserved_mib"),
                "validation_status": validation.get("status"),
                "validation_issues": validation.get("issues", []),
                "validation_warnings": validation.get("warnings", []),
                "wall_seconds": round(time.monotonic() - request_started, 3),
            })

            if raw.get("load_seconds") != 0.0:
                raise RuntimeError("Per-request model load time was not zero")
            if raw.get("inference_seconds", 0) <= 0:
                raise RuntimeError("Inference duration was not recorded")
            if raw.get("gpu_peak_allocated_mib", 0) <= 0:
                raise RuntimeError("GPU allocated memory metric is missing")
            if raw.get("gpu_peak_reserved_mib", 0) < raw.get("gpu_peak_allocated_mib", 0):
                raise RuntimeError("GPU memory metrics are inconsistent")

        expected_completed = 3

        if args.stress_queue:
            # Start more requests than the active slot plus the bounded
            # waiting queue can hold. A short admission wait makes saturation
            # deterministic enough for a smoke check without changing the
            # production default (2 seconds).
            import threading

            client.queue_wait_timeout = 0.05
            request_count = 8
            barrier = threading.Barrier(request_count)

            def submit_stress_request(index: int):
                barrier.wait(timeout=10.0)
                return client.run_worker(
                    image,
                    "image/png",
                    "evidence",
                    profile="standard",
                )

            accepted = []
            busy_count = 0
            with ThreadPoolExecutor(max_workers=request_count) as pool:
                futures = [
                    pool.submit(submit_stress_request, index)
                    for index in range(request_count)
                ]
                for future in as_completed(futures, timeout=900):
                    try:
                        raw = future.result()
                    except VLMQueueFullError:
                        busy_count += 1
                        continue
                    if raw.get("worker_pid") not in worker_pids:
                        raise RuntimeError("Queue stress request used a second worker PID")
                    if raw.get("verified_evidence") is not False:
                        raise RuntimeError("Queue stress altered the VLM trust boundary")
                    accepted.append(raw)

            if busy_count < 1:
                raise RuntimeError("Queue stress did not observe bounded-queue backpressure")
            if not accepted:
                raise RuntimeError("Queue stress did not complete any accepted request")

            expected_completed += len(accepted)
            report["queue_stress"] = {
                "submitted": request_count,
                "completed": len(accepted),
                "retryable_busy": busy_count,
                "queue_capacity": client.queue_capacity,
                "admission_wait_seconds": client.queue_wait_timeout,
            }

        status = client.status()
        report["status_before_shutdown"] = status
        report["total_wall_seconds"] = round(time.monotonic() - started, 3)

        if len(worker_pids) != 1:
            raise RuntimeError("Scene/evidence/OCR did not share one worker PID")
        if status.get("worker_starts") != 1:
            raise RuntimeError("Resident worker was started more than once")
        if status.get("requests_completed") != expected_completed or status.get("requests_failed") != 0:
            raise RuntimeError("Unexpected resident worker request counters")
        if status.get("model_loaded") is not True or status.get("process_alive") is not True:
            raise RuntimeError("Resident worker/model is not alive and ready")
        if status.get("worker_pid") not in worker_pids:
            raise RuntimeError("Client status PID differs from inference responses")
        if status.get("queue_depth") != 0:
            raise RuntimeError("Resident worker queue did not drain")

        report["worker_pid"] = next(iter(worker_pids))
        report["real_gpu_inference"] = True
        print("PASS: scene, evidence and OCR used one loaded Qwen3-VL process.", flush=True)
        print(json.dumps(report["requests"], ensure_ascii=False, indent=2), flush=True)

    finally:
        client.close()

    shutdown = client.status()
    lock_released = False
    with lock_path.open("a") as lock_stream:
        try:
            fcntl.flock(lock_stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            lock_released = True
            fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)
        except BlockingIOError:
            lock_released = False

    report["shutdown"] = shutdown
    report["gpu_worker_lock_released"] = lock_released

    if shutdown.get("process_alive") is not False:
        raise SystemExit("FAIL: resident worker process remained alive after close()")
    if not lock_released:
        raise SystemExit("FAIL: GPU inference lock was not released")
    if not report.get("real_gpu_inference"):
        raise SystemExit("FAIL: real GPU inference did not complete")

    report["result"] = "PASS"
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print("\n===== RESIDENT VLM GPU SMOKE TEST =====", flush=True)
    print(rendered, flush=True)

    if args.report:
        destination = args.report.expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered + "\n", encoding="utf-8")
        print("JSON report written:", destination, flush=True)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("Interrupted")
