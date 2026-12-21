from __future__ import annotations

import ast
import os
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


LLM_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LLM_ROOT / "private/vlm_integration"))

from resident_vlm_client import (  # noqa: E402
    ResidentVLMClient,
    VLMQueueFullError,
    VLMRetryableBusyError,
)


FAKE_WORKER = textwrap.dedent(
    """
    import json
    import os
    import sys
    import time
    from pathlib import Path

    if os.getenv("FAKE_WORKER_BUSY") == "1":
        print(json.dumps({
            "type": "startup_error",
            "model_loaded": False,
            "error_type": "VLMWorkerBusy",
        }), flush=True)
        sys.exit(2)

    print(json.dumps({
        "type": "ready",
        "model_loaded": True,
        "model_load_seconds": 0.01,
    }), flush=True)

    for line in sys.stdin:
        request = json.loads(line)
        if request.get("command") == "shutdown":
            print(json.dumps({"type": "bye"}), flush=True)
            break

        if (
            request.get("scope") == "evidence"
            and os.getenv("FAKE_CRASH_ON_EVIDENCE") == "1"
        ):
            os._exit(17)

        marker = os.getenv("FAKE_WORKER_STARTED_FILE")
        if marker:
            Path(marker).write_text("started", encoding="utf-8")

        time.sleep(float(os.getenv("FAKE_WORKER_DELAY", "0")))
        print(json.dumps({
            "id": request["id"],
            "ok": True,
            "result": {
                "scope": request["scope"],
                "profile": request.get("profile", "standard"),
                "pid": os.getpid(),
                "actual_model": True,
                "verified_evidence": False,
            },
        }), flush=True)
    """
)


def make_client(
    tmp_path: Path,
    *,
    queue_capacity: int = 3,
    queue_wait_timeout: float = 0.05,
    environment: dict[str, str] | None = None,
) -> ResidentVLMClient:
    worker = tmp_path / "fake_resident_worker.py"
    worker.write_text(FAKE_WORKER, encoding="utf-8")
    return ResidentVLMClient(
        root=tmp_path,
        base_dir=tmp_path,
        python_executable=Path(sys.executable),
        worker_path=worker,
        environment=environment or os.environ.copy(),
        queue_capacity=queue_capacity,
        queue_wait_timeout=queue_wait_timeout,
        startup_timeout=5.0,
        request_timeout=5.0,
    )


def test_resident_worker_reuses_one_process_and_supports_ocr_profile(
    tmp_path: Path,
) -> None:
    client = make_client(tmp_path)
    try:
        first = client.run_worker(
            b"fake-png",
            "image/png",
            "scene",
        )
        second = client.run_worker(
            b"fake-jpeg",
            "image/jpeg",
            "evidence",
            profile="ocr_v2",
        )

        assert first["pid"] == second["pid"]
        assert first["profile"] == "standard"
        assert second["profile"] == "ocr_v2"

        status = client.status()
        assert status["worker_starts"] == 1
        assert status["requests_completed"] == 2
        assert status["model_loaded"] is True
        assert status["queue_capacity"] == 3
    finally:
        client.close()


def test_bounded_queue_returns_retryable_busy_error(
    tmp_path: Path,
) -> None:
    marker = tmp_path / "worker-started.txt"
    environment = os.environ.copy()
    environment["FAKE_WORKER_STARTED_FILE"] = str(marker)
    environment["FAKE_WORKER_DELAY"] = "0.35"

    client = make_client(
        tmp_path,
        queue_capacity=1,
        queue_wait_timeout=0.01,
        environment=environment,
    )

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            active = pool.submit(
                client.run_worker,
                b"first",
                "image/png",
                "scene",
            )

            deadline = time.monotonic() + 3.0
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert marker.exists(), "fake worker did not begin its first request"

            queued = pool.submit(
                client.run_worker,
                b"second",
                "image/png",
                "scene",
            )

            deadline = time.monotonic() + 2.0
            while client.status()["queue_depth"] < 1 and time.monotonic() < deadline:
                time.sleep(0.005)
            assert client.status()["queue_depth"] == 1

            with pytest.raises(VLMQueueFullError):
                client.run_worker(
                    b"third",
                    "image/png",
                    "scene",
                )

            assert active.result(timeout=5)["scope"] == "scene"
            assert queued.result(timeout=5)["scope"] == "scene"
    finally:
        client.close()


def test_worker_crash_is_restarted_before_next_request(
    tmp_path: Path,
) -> None:
    environment = os.environ.copy()
    environment["FAKE_CRASH_ON_EVIDENCE"] = "1"
    client = make_client(tmp_path, environment=environment)

    try:
        with pytest.raises(RuntimeError):
            client.run_worker(
                b"crash",
                "image/png",
                "evidence",
            )

        result = client.run_worker(
            b"after-restart",
            "image/png",
            "scene",
        )

        assert result["scope"] == "scene"
        assert client.status()["worker_starts"] == 2
        assert client.status()["requests_completed"] == 1
        assert client.status()["requests_failed"] == 1
    finally:
        client.close()


def test_model_loading_is_outside_per_request_observe_function() -> None:
    worker_path = (
        LLM_ROOT
        / "private/vlm_integration/qwen3_vl_resident_worker.py"
    )
    tree = ast.parse(worker_path.read_text(encoding="utf-8"))
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    load_source = ast.get_source_segment(
        worker_path.read_text(encoding="utf-8"),
        functions["load_runtime"],
    )
    observe_source = ast.get_source_segment(
        worker_path.read_text(encoding="utf-8"),
        functions["observe"],
    )

    assert "from_pretrained" in load_source
    assert "from_pretrained" not in observe_source



def test_inspect_returns_http_503_when_vlm_queue_is_busy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    import ai_case_file.main as main_module

    class RetryableBusy(RuntimeError):
        retryable = True

    def busy(*args, **kwargs):
        raise RetryableBusy("queue full")

    monkeypatch.setattr(
        main_module.vlm,
        "observe_scene_crop",
        busy,
    )

    async def send_request():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            create = await client.post(
                "/api/sessions",
                json={"case_id": "ai-lab-secret"},
            )
            assert create.status_code == 200
            session_id = create.json()["session"]["id"]
            return await client.post(
                f"/api/sessions/{session_id}/inspect",
                json={"x": 0.10, "y": 0.70},
            )

    import asyncio

    response = asyncio.run(send_request())
    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"


def test_gpu_lock_contention_is_a_retryable_busy_condition(
    tmp_path: Path,
) -> None:
    environment = os.environ.copy()
    environment["FAKE_WORKER_BUSY"] = "1"
    client = make_client(tmp_path, environment=environment)

    try:
        with pytest.raises(VLMRetryableBusyError):
            client.run_worker(
                b"busy",
                "image/png",
                "scene",
            )
    finally:
        client.close()


def test_final_runtime_patches_legacy_and_v3_transport_classes() -> None:
    recovery_path = (
        LLM_ROOT
        / "private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment"
        / "game_v3/final_runtime_recovery_v1.py"
    )
    source = recovery_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    dotted_assignments = {
        ast.unparse(target)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        for target in node.targets
    }

    assert "original_vlm.Qwen3VLTransport.run_worker" in dotted_assignments
    assert "legacy_vlm.Qwen3VLTransport.run_worker" in dotted_assignments
    assert "LegacyEvidenceOCRTransport.run_ocr_worker" in dotted_assignments
    assert "EvidenceOCRTransport.run_ocr_worker" in dotted_assignments



def test_gpu_smoke_script_builds_a_valid_synthetic_png() -> None:
    import importlib.util
    import struct
    import zlib

    script_path = (
        LLM_ROOT / "reproducibility/validate_resident_vlm_gpu.py"
    )
    source = script_path.read_text(encoding="utf-8")
    ast.parse(source)

    spec = importlib.util.spec_from_file_location(
        "validate_resident_vlm_gpu_test",
        script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    payload = module.make_fixture_png(32, 24)
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")

    cursor = 8
    chunks: dict[bytes, bytes] = {}
    while cursor < len(payload):
        size = struct.unpack(">I", payload[cursor:cursor + 4])[0]
        kind = payload[cursor + 4:cursor + 8]
        body = payload[cursor + 8:cursor + 8 + size]
        crc = struct.unpack(
            ">I",
            payload[cursor + 8 + size:cursor + 12 + size],
        )[0]
        assert crc == zlib.crc32(kind + body) & 0xFFFFFFFF
        chunks[kind] = chunks.get(kind, b"") + body
        cursor += 12 + size
        if kind == b"IEND":
            break

    width, height, bit_depth, color_type, *_ = struct.unpack(
        ">IIBBBBB", chunks[b"IHDR"]
    )
    assert (width, height, bit_depth, color_type) == (32, 24, 8, 2)
    assert len(zlib.decompress(chunks[b"IDAT"])) == (width * 3 + 1) * height
    assert b"IEND" in chunks


def test_resident_worker_reports_the_same_pid_as_client_status() -> None:
    client_path = (
        LLM_ROOT / "private/vlm_integration/resident_vlm_client.py"
    )
    client_source = client_path.read_text(encoding="utf-8")
    tree = ast.parse(client_source)
    status_function = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "status"
    )
    status_source = ast.get_source_segment(client_source, status_function)
    assert '"worker_pid"' in status_source

    worker_path = (
        LLM_ROOT / "private/vlm_integration/qwen3_vl_resident_worker.py"
    )
    worker_source = worker_path.read_text(encoding="utf-8")
    assert 'result["worker_pid"] = os.getpid()' in worker_source
