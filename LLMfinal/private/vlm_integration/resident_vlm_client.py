from __future__ import annotations

import atexit
import json
import os
import queue
import select
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

from concurrent.futures import Future, TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any


class VLMRetryableBusyError(RuntimeError):
    """Base class for temporary VLM backpressure that clients may retry."""

    retryable = True


class VLMQueueFullError(VLMRetryableBusyError):
    """Raised when the bounded VLM waiting queue cannot accept a request."""


class ResidentVLMClient:
    """One persistent Qwen3-VL process with a bounded FIFO request queue."""

    def __init__(
        self,
        *,
        root: Path,
        base_dir: Path,
        python_executable: Path,
        worker_path: Path,
        environment: dict[str, str] | None = None,
        queue_capacity: int = 3,
        queue_wait_timeout: float = 2.0,
        startup_timeout: float = 180.0,
        request_timeout: float = 180.0,
    ) -> None:
        if queue_capacity < 1:
            raise ValueError("queue_capacity must be positive")

        self.root = Path(root).resolve()
        self.base_dir = Path(base_dir).resolve()
        self.python_executable = str(Path(python_executable).resolve())
        self.worker_path = str(Path(worker_path).resolve())
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.queue_capacity = queue_capacity
        self.queue_wait_timeout = queue_wait_timeout
        self.startup_timeout = startup_timeout
        self.request_timeout = request_timeout
        self.environment = dict(environment or os.environ)

        self.environment.update({
            "PYTHONPATH": str(self.root / "private/vlm_runtime_deps"),
            "HF_HOME": str(self.root / "private/hf_home"),
            "XDG_CACHE_HOME": str(self.root / "private/cache"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "CUDA_VISIBLE_DEVICES": "0",
        })

        self._queue: queue.Queue[dict[str, Any] | None] = queue.Queue(
            maxsize=queue_capacity
        )
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._process: subprocess.Popen[str] | None = None
        self._state = "not_started"
        self._model_loaded = False
        self._model_load_seconds: float | None = None
        self._active = False
        self._closed = False
        self._last_error_type: str | None = None
        self._requests_completed = 0
        self._requests_failed = 0
        self._worker_starts = 0

        atexit.register(self.close)

    def run_worker(
        self,
        image_bytes: bytes,
        mime_type: str,
        scope: str,
        profile: str = "standard",
    ) -> dict[str, Any]:
        if scope not in {"scene", "evidence"}:
            raise ValueError("Invalid analysis scope")
        if profile not in {"standard", "ocr_v2"}:
            raise ValueError("Invalid VLM request profile")
        if profile == "ocr_v2" and scope != "evidence":
            raise ValueError("OCR profile is evidence-only")
        if mime_type not in {"image/png", "image/jpeg"}:
            raise ValueError("Unsupported image format")
        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise ValueError("Empty image")
        if len(image_bytes) > 10 * 1024**2:
            raise ValueError("Image exceeds size limit")

        suffix = ".png" if mime_type == "image/png" else ".jpg"
        request_dir = Path(tempfile.mkdtemp(
            prefix="resident_vlm_request_",
            dir=str(self.base_dir),
        ))
        image_path = request_dir / ("input" + suffix)
        try:
            image_path.write_bytes(image_bytes)
        except Exception:
            shutil.rmtree(request_dir, ignore_errors=True)
            raise

        future: Future[dict[str, Any]] = Future()
        item = {
            "id": uuid.uuid4().hex,
            "scope": scope,
            "profile": profile,
            "image_path": str(image_path),
            "request_dir": str(request_dir),
            "future": future,
            "queued_at": time.monotonic(),
        }

        try:
            with self._lock:
                if self._closed:
                    raise RuntimeError("Resident VLM client is closed")
                if self._thread is None:
                    self._thread = threading.Thread(
                        target=self._dispatch,
                        name="resident-vlm-dispatcher",
                        daemon=True,
                    )
                    self._thread.start()

            self._queue.put(item, timeout=self.queue_wait_timeout)
        except queue.Full as exc:
            shutil.rmtree(request_dir, ignore_errors=True)
            raise VLMQueueFullError(
                "VLM request queue is full; retry shortly"
            ) from exc
        except Exception:
            shutil.rmtree(request_dir, ignore_errors=True)
            raise

        maximum_wait = (
            self.startup_timeout
            + (self.queue_capacity + 1) * self.request_timeout
            + self.queue_wait_timeout
            + 10.0
        )
        try:
            return future.result(timeout=maximum_wait)
        except FutureTimeout as exc:
            # The dispatcher owns the temporary image and will remove it after
            # the request has completed or the worker has been restarted.
            raise TimeoutError("Timed out waiting for resident VLM response") from exc

    def status(self) -> dict[str, Any]:
        with self._lock:
            process_alive = (
                self._process is not None
                and self._process.poll() is None
            )
            return {
                "worker_state": self._state,
                "model_loaded": bool(self._model_loaded and process_alive),
                "process_alive": process_alive,
                "worker_pid": self._process.pid if process_alive else None,
                "active_request": self._active,
                "queue_depth": self._queue.qsize(),
                "queue_capacity": self.queue_capacity,
                "requests_completed": self._requests_completed,
                "requests_failed": self._requests_failed,
                "worker_starts": self._worker_starts,
                "model_load_seconds": self._model_load_seconds,
                "last_error_type": self._last_error_type,
            }

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            thread = self._thread

        if thread is not None and thread.is_alive():
            try:
                self._queue.put(None, timeout=1.0)
            except queue.Full:
                # Shutdown should not leave queued request files or futures
                # behind. The in-flight request is allowed to finish.
                while True:
                    try:
                        item = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if item is not None:
                        future = item["future"]
                        if not future.done():
                            future.set_exception(
                                RuntimeError("Resident VLM client is shutting down")
                            )
                        shutil.rmtree(item["request_dir"], ignore_errors=True)
                    self._queue.task_done()
                try:
                    self._queue.put_nowait(None)
                except queue.Full:
                    pass
            thread.join(timeout=5.0)

        self._terminate_process()
        with self._lock:
            self._state = "stopped"
            self._model_loaded = False

    def _dispatch(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                self._queue.task_done()
                break

            future: Future[dict[str, Any]] = item["future"]
            try:
                if future.set_running_or_notify_cancel():
                    result = self._execute(item)
                    with self._lock:
                        self._requests_completed += 1
                    future.set_result(result)
            except Exception as exc:
                with self._lock:
                    self._requests_failed += 1
                    self._last_error_type = type(exc).__name__
                if not future.done():
                    future.set_exception(exc)
            finally:
                shutil.rmtree(item["request_dir"], ignore_errors=True)
                with self._lock:
                    self._active = False
                    if (
                        self._process is not None
                        and self._process.poll() is None
                        and self._model_loaded
                    ):
                        self._state = "ready"
                    elif not self._closed:
                        self._state = "error"
                self._queue.task_done()

        self._terminate_process()

    def _execute(self, item: dict[str, Any]) -> dict[str, Any]:
        self._ensure_worker()
        with self._lock:
            self._active = True
            self._state = "busy"

        process = self._process
        if process is None or process.poll() is not None or process.stdin is None:
            raise RuntimeError("Resident VLM worker is not running")

        request = {
            "id": item["id"],
            "image_path": item["image_path"],
            "scope": item["scope"],
            "profile": item["profile"],
        }
        try:
            process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            process.stdin.flush()
            response = self._read_json_line(process, self.request_timeout)
        except Exception:
            # A broken pipe, timeout, or truncated response leaves the JSONL
            # stream out of sync. Discard the process before serving next item.
            self._terminate_process()
            raise
        if response.get("id") != item["id"]:
            self._terminate_process()
            raise RuntimeError("Resident VLM protocol response ID mismatch")

        if response.get("ok") is not True:
            error_type = str(response.get("error_type", "WorkerError"))
            raise RuntimeError("Resident VLM request failed: " + error_type)

        result = response.get("result")
        if not isinstance(result, dict):
            self._terminate_process()
            raise RuntimeError("Resident VLM returned an invalid result")
        return result

    def _ensure_worker(self) -> None:
        process = self._process
        if process is not None and process.poll() is None and self._model_loaded:
            return

        self._terminate_process()
        with self._lock:
            self._state = "starting"
            self._model_loaded = False

        process = subprocess.Popen(
            [self.python_executable, self.worker_path, "--serve"],
            cwd=str(self.root),
            env=self.environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            close_fds=True,
        )
        with self._lock:
            self._process = process
            self._worker_starts += 1

        try:
            ready = self._read_json_line(process, self.startup_timeout)
            if (
                ready.get("type") == "startup_error"
                and ready.get("error_type") == "VLMWorkerBusy"
            ):
                raise VLMRetryableBusyError(
                    "The VLM GPU worker is already active; retry shortly"
                )
            if (
                ready.get("type") != "ready"
                or ready.get("model_loaded") is not True
            ):
                raise RuntimeError(
                    "Resident VLM startup failed: "
                    + str(ready.get("error_type", "InvalidReadyMessage"))
                )
            with self._lock:
                self._model_loaded = True
                self._model_load_seconds = float(
                    ready.get("model_load_seconds", 0.0)
                )
                self._state = "ready"
                self._last_error_type = None
        except Exception:
            self._terminate_process()
            raise

    @staticmethod
    def _read_json_line(
        process: subprocess.Popen[str],
        timeout: float,
    ) -> dict[str, Any]:
        stream = process.stdout
        if stream is None:
            raise RuntimeError("Resident VLM stdout is unavailable")

        readable, _, _ = select.select([stream], [], [], timeout)
        if not readable:
            raise TimeoutError("Resident VLM worker response timed out")

        line = stream.readline()
        if not line:
            raise RuntimeError("Resident VLM worker exited unexpectedly")

        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Resident VLM worker returned invalid JSON") from exc

        if not isinstance(message, dict):
            raise RuntimeError("Resident VLM worker returned an invalid message")
        return message

    def _terminate_process(self) -> None:
        with self._lock:
            process = self._process
            self._process = None
            self._model_loaded = False

        if process is None:
            return

        if process.poll() is None and process.stdin is not None:
            try:
                process.stdin.write(json.dumps({"command": "shutdown"}) + "\n")
                process.stdin.flush()
                process.wait(timeout=3.0)
            except Exception:
                try:
                    process.terminate()
                    process.wait(timeout=3.0)
                except Exception:
                    try:
                        process.kill()
                        process.wait(timeout=2.0)
                    except Exception:
                        pass

        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass


_DEFAULT_CLIENT: ResidentVLMClient | None = None
_DEFAULT_LOCK = threading.Lock()


def get_default_client() -> ResidentVLMClient:
    global _DEFAULT_CLIENT
    with _DEFAULT_LOCK:
        if _DEFAULT_CLIENT is None:
            root = Path(__file__).resolve().parents[2]
            base_dir = Path(__file__).resolve().parent
            _DEFAULT_CLIENT = ResidentVLMClient(
                root=root,
                base_dir=base_dir,
                python_executable=root / ".venv-train/bin/python",
                worker_path=base_dir / "qwen3_vl_resident_worker.py",
                queue_capacity=int(
                    os.getenv("AI_CASE_VLM_QUEUE_CAPACITY", "3")
                ),
                queue_wait_timeout=float(
                    os.getenv("AI_CASE_VLM_QUEUE_WAIT_SECONDS", "2")
                ),
                startup_timeout=float(
                    os.getenv("AI_CASE_VLM_STARTUP_TIMEOUT_SECONDS", "180")
                ),
                request_timeout=float(
                    os.getenv("AI_CASE_VLM_REQUEST_TIMEOUT_SECONDS", "180")
                ),
            )
        return _DEFAULT_CLIENT
