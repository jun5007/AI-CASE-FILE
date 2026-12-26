# Resident Qwen3-VL Worker — Implementation Note

- Date: 2026-12-21
- Branch: **feat/resident-vlm-worker**
- Depends on: **fix/final-runtime-async-inference**
- Runtime entry point: **private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py**
- Verification scope: CPU protocol/lifecycle tests and static integration review
- Real GPU inference: **not executed in this environment**

## What changed

The final runtime previously launched a Python worker for each image request. Each child process initialized AutoProcessor and Qwen3VLForConditionalGeneration, then exited after one generation.

The updated path uses one lazily started, long-lived process:

1. The API transport writes an image into a private temporary directory.
2. A bounded FIFO queue accepts at most three waiting requests, in addition to the one request being processed.
3. A single dispatcher sends JSONL requests to one resident worker process.
4. The resident process loads the processor and Qwen3-VL model once at startup, then reuses them for scene, object/evidence, and OCR-profile requests.
5. The existing scene-quality and observation validators still run in the API process after inference.
6. Temporary image files are removed after each request.

The resident process is shared through a module-level client singleton, so scene and evidence transports do not start separate copies of the same model.

The final release import chain includes both legacy and V3 transport classes. The recovery installer explicitly routes both base transport classes and both OCR adapter classes to the same resident client; otherwise, requests through the legacy import path could continue to start one-shot workers.

## Preserved request profiles and trust boundaries

| Request profile | Scope | Prompt behavior |
|---|---|---|
| standard | scene | V4 scene observation prompt; large visible objects and spatial layout only; up to 96 generated tokens |
| standard | evidence | Existing object-description prompt; visible appearance only; up to 192 generated tokens |
| ocr_v2 | evidence | Existing record/document OCR prompt; readable text only; up to 128 generated tokens |

The OCR profile is routed through the same resident process and queue. It no longer starts a separate GPU child that would contend for the shared GPU lock.

The worker returns observations as **unverified**. It cannot create canonical evidence, unlock evidence, change a score, or influence the deterministic verdict. The existing validate_observation, validate_discovered_evidence, validate_scene_quality, grounding, and verdict-policy paths remain outside the worker.

## Backpressure and lifecycle

- Waiting queue capacity: 3 requests.
- Queue admission wait: 2 seconds by default.
- Requests are processed sequentially by the single GPU worker.
- A full queue or an already-held GPU worker lock raises a retryable busy exception.
- The inspect API maps that backpressure to HTTP 503 with Retry-After: 2.
- The visual analyzer re-raises only exceptions marked retryable; ordinary model and validation failures retain the existing metadata fallback. Before returning HTTP 503, the inspect API persists the deterministic evidence discovery already recorded in the session.
- Default worker startup and per-request timeouts are 180 seconds.
- Environment overrides:
  - AI_CASE_VLM_QUEUE_CAPACITY
  - AI_CASE_VLM_QUEUE_WAIT_SECONDS
  - AI_CASE_VLM_STARTUP_TIMEOUT_SECONDS
  - AI_CASE_VLM_REQUEST_TIMEOUT_SECONDS
- A failed or desynchronized JSONL exchange discards the child process; the next request can start a fresh worker.
- The child holds the GPU lock for its lifetime and uses Linux PR_SET_PDEATHSIG so it exits if the API parent dies.
- The API client also requests a graceful shutdown at process exit.

The first VLM request after server startup still pays model-loading time. Later requests reuse the loaded model. Status output distinguishes configured files from the resident process/model-loaded state.

## Tests

source/tests/test_resident_vlm_client.py uses a fake JSONL worker to test:

- reuse of one process across repeated requests;
- standard and OCR profile routing;
- bounded queue behavior and retryable busy errors;
- process restart after a worker crash;
- model loading being isolated from the per-request observation function;
- HTTP 503 behavior for retryable VLM backpressure.

These tests verify the parent/worker protocol and queue lifecycle without importing CUDA or loading model weights. They do **not** establish actual GPU compatibility, model quality, VRAM usage, throughput, or full-game correctness.

## Operational checks still required

Before enabling this change on the original Linux/NVIDIA runtime:

1. Confirm the .venv-train/bin/python environment has the expected PyTorch, Transformers, Pillow, and Qwen3-VL dependencies.
2. Start the exact final launcher and verify the status endpoint reports model_loaded: true after the first image request.
3. Run one scene request, one object/evidence request, and one OCR request; confirm all use the same worker PID/start count and their expected validators.
4. Submit concurrent requests until queue saturation; confirm excess requests receive a retryable 503 rather than a 500 or silent drop.
5. Stop the launcher and confirm the resident child exits and the GPU lock is released.
6. Verify the original evidence, verdict, and truth-timeline security tests against the final runtime import chain.

No real GPU run or end-to-end game session is claimed by this implementation note.
