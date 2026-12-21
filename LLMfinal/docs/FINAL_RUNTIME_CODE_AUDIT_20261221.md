# Final GPU Runtime — Static Code Audit

- Audit date: 2026-12-21
- Target repository: `jun5007/AI-CASE-FILE`
- Target branch: `main`
- Target runtime entry point: `LLMfinal/private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py`
- Audit type: read-only source inspection and CI-scope review
- Runtime execution: **not performed**
- Code changes: **none** in the runtime implementation

## Executive assessment

The final runtime contains several deliberate safety boundaries: evidence-scoped retrieval, unverified VLM observations, server-side deterministic verdicts, protected truth-timeline routes, a localhost-bound launcher, and a single Uvicorn worker in the supplied launch script.

The highest-priority engineering risks found in the inspected source are:

1. Synchronous inference and subprocess calls execute from asynchronous FastAPI endpoints, which can block the single Uvicorn worker's event loop.
2. The VLM transport starts a new subprocess per request, and that subprocess loads the processor and model before inference. A non-blocking file lock rejects concurrent VLM requests rather than queueing them.
3. The current GitHub Actions workflow validates submission metadata and the public CPU source test suite, but does not import or exercise the final GPU runtime entry point.

These are code-path findings, not claims that a live deployment has failed. No confirmed critical vulnerability was established by this static review. This was not a penetration test, dependency vulnerability scan, or live GPU execution.

## Runtime path inspected

The supplied launcher starts:

`v4_final_recovery_game_app:app`

from `launch_final_game.sh`, with the game API bound to `127.0.0.1:8785` and `--workers 1`. The entry-point module imports the V4 compact actor and recovery chain, then installs final process-local runtime patches.

Relevant files:

- `reproducibility/launch_final_game.sh`
- `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py`
- `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_compact_actor_game_app.py`
- `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/final_runtime_recovery_v1.py`
- `private/vlm_integration/final_roles_game_app.py`
- `private/vlm_integration/scene_v4_transport.py`

The V4 runtime is layered on top of earlier modules and installs process-local routing/grounding behavior. That history matters: tests must exercise the exact final import chain, not only the underlying public CPU package.

## Findings

### P1 — Synchronous inference blocks the async API event loop

**Evidence**

- `source/src/ai_case_file/main.py:157-175`: the `async def inspect` endpoint calls `vlm.observe_scene_crop(...)` directly.
- `private/vlm_integration/qwen3_vl_transport_recovery_v1.py:107-119`: the evidence/object VLM transport used by the inspect path invokes blocking `subprocess.run(..., timeout=180)`. The separate full-scene path does the same in `private/vlm_integration/scene_v4_transport.py:119-131`.
- `source/src/ai_case_file/main.py:206-230`: the async chat endpoint calls suspect/detective service methods directly.
- `source/src/ai_case_file/main.py:271-303`: the async report endpoint calls `judge_service.analyze(...)` directly.
- `private/vlm_integration/persona_v2_transport.py:131-133`: the V2 transport used by the final release chain uses blocking `urlopen` with a 90-second timeout. The final detective/Qwen path also uses synchronous local HTTP requests.
- `reproducibility/launch_final_game.sh:193-197`: Uvicorn is launched with `--workers 1`.

**Impact**

While one request waits on model loading, subprocess execution, or a local model-server response, the single event loop may be unable to serve other requests. Under concurrent use this can look like a frozen UI, delayed health/status requests, or cascading request latency.

**Recommended fix**

Move blocking inference calls out of async route handlers using `starlette.concurrency.run_in_threadpool` / `asyncio.to_thread`, or replace transports with genuinely asynchronous clients. Keep request timeouts and cancellation behavior explicit. Do not simply increase the Uvicorn worker count before verifying session persistence, file locks, memory isolation, and GPU resource policy.

**Acceptance tests**

- A deliberately delayed mock inference must not block an independent `/api/health` request.
- Concurrent inspect/chat/report requests must complete or return a bounded, explicit busy response.
- The original session, evidence, and verdict security tests must still pass.

### P1 — VLM model cold-start on each request; busy lock rejects parallel calls

**Evidence**

- `private/vlm_integration/qwen3_vl_transport_recovery_v1.py:107-119` and `private/vlm_integration/scene_v4_transport.py:119-131`: launch a new Python subprocess for each evidence/object or full-scene inference request.
- `private/vlm_integration/qwen3_vl_worker_v3_headroom6000_mkyhg369.py:84-95` and `private/vlm_integration/qwen3_vl_worker_v4_headroom6000_wha6ygx6.py:88-99`: load `AutoProcessor` and `Qwen3VLForConditionalGeneration` inside each worker's observation function.
- `private/vlm_integration/qwen3_vl_worker_v3_headroom6000_mkyhg369.py:190-200` and `private/vlm_integration/qwen3_vl_worker_v4_headroom6000_wha6ygx6.py:194-204`: obtain a non-blocking exclusive `flock`; if the lock is busy, the worker raises `VLM worker busy`.

**Impact**

Each new subprocess repeats model and processor initialization. A second simultaneous request can fail immediately rather than wait in a controlled queue. The 180-second subprocess timeout also means slow initialization/inference can occupy a request for a long time.

**Recommended fix**

Use a long-lived VLM worker that loads the model once at startup and accepts bounded requests through a local IPC/API queue. Keep a single-GPU concurrency limit, but queue or explicitly reject with a retryable status instead of relying on a hidden file-lock failure. Add readiness checks that distinguish “files present” from “model loaded and inference-ready.”

**Acceptance tests**

- Model initialization occurs once per worker lifetime.
- A second concurrent request is queued or receives a documented retryable response.
- Worker crash/restart, timeout, invalid image, and CUDA-unavailable paths are covered.

### P1 — Final GPU runtime has no matching automated integration-test job

**Evidence**

- `.github/workflows/submission-check.yml:28-29`: submission validation runs with `--metadata-only`.
- `.github/workflows/submission-check.yml:51`: the test job runs `python -m pytest tests -q` from the public CPU source package.
- The tracked automated test suite is under `LLMfinal/source/tests/`; no corresponding test suite was found for the final V4 entry point under `LLMfinal/private/`.
- `source/tests/test_stage014a_end_to_end.py:84 onward` exercises the safe default rules/metadata mode and explicitly forbids external AI calls; it is useful for the CPU fallback contract, but it is not a final Qwen3/VLM GPU integration test.

**Impact**

A green CPU CI result is meaningful for the public deterministic core, but it does not prove that the final V4 import chain, runtime patch installation, worker paths, GPU model loading, VLM validation, or LLM/RAG wiring works end-to-end.

**Recommended fix**

Add a separate final-runtime contract test job. It should import the exact final entry point with mocked local model servers and mocked VLM worker processes, then verify route registration, worker selection, data scoping, fallback behavior, and security boundaries. Keep real GPU smoke tests as an optional self-hosted runner or documented manual gate.

**Acceptance tests**

- Import `v4_final_recovery_game_app:app` in a clean test process with secrets and GPU dependencies stubbed.
- Assert final status endpoints report the selected V4 recovery configuration.
- Assert evidence observations are session-scoped and remain unverified.
- Assert VLM output cannot create evidence, unlock evidence, or alter verdicts.
- Assert report/truth-timeline guards remain active after all import-time patches.
- Assert the no-GPU test job does not claim real model inference.

### P2 — Scene-observation cache and lock maps have no eviction policy

**Evidence**

- `private/vlm_integration/scene_observation_api.py:18-19`: `cache` and `locks` are unbounded dictionaries.
- `private/vlm_integration/scene_observation_api.py:139`: successful payloads are retained in `cache`; the inspected module has no TTL/LRU eviction or session cleanup path.

**Impact**

In a long-running process, unique session/image keys accumulate in both dictionaries. This is a gradual memory-growth risk, especially if many sessions are created.

**Recommended fix**

Use a bounded TTL/LRU cache, remove per-key locks after requests complete when safe, and clear session-scoped entries when a session is deleted/expired. Record cache hit, miss, eviction, and current-size metrics.

**Acceptance tests**

- Cache and lock counts remain under a configured bound after many simulated sessions.
- Expired entries are not returned.
- Concurrent requests for the same key still deduplicate safely.

### P2 — Import-time monkey-patching and route-internal mutation make the final app brittle

**Evidence**

- `private/vlm_integration/final_runtime_recovery_v1.py`: installs process-local class-method replacements and worker-path overrides.
- `private/vlm_integration/verdict_security.py:84 onward`: replaces FastAPI route `dependant.call` functions.
- `private/vlm_integration/final_submission_policy.py:124 onward`: replaces report/solve route callables.
- `private/vlm_integration/investigation_memory_api.py:170 onward`: constructs replacement `APIRoute` instances during installation.
- Multiple application modules import prior app modules and mutate shared module/class objects at import time.

**Impact**

The final behavior depends on import order and patch installation order. A refactor, new route, FastAPI upgrade, or alternate test import order can silently skip a guard or replace a previously installed wrapper.

**Recommended fix**

Treat this as a structural refactor, not a quick patch. Move toward an explicit application factory and dependency injection for transports/policies; use documented router dependencies or middleware rather than mutating `dependant.call`. Until then, keep one canonical entry point and add tests asserting each security patch is installed exactly once.

**Acceptance tests**

- App factory can be built twice in isolated test processes without duplicate routes or cross-test global state.
- Every guarded route has exactly one expected security wrapper.
- Tests verify the runtime import order and the final installed transport identities.

## Deployment boundary

The supplied launcher binds the game API to `127.0.0.1` and uses one Uvicorn worker. That is a useful local-only default. The reviewed session APIs primarily resolve access from a session identifier; this audit did not establish a live exploit, but a public reverse proxy or a bind to `0.0.0.0` would require explicit user authentication, session ownership checks, rate limiting, and private/no-store handling for session and investigation-memory responses. Do not expose the current local launcher publicly without a deployment-specific security review.

## What was positively observed

- VLM output is represented as unverified and carries explicit false permissions for unlocking evidence or affecting verdicts in the inspected transports.
- Discovered-evidence checks exist in the evidence OCR path.
- The runtime launch script binds to loopback and starts one game API worker.
- Report submission and truth-timeline handling have dedicated policy/security wrappers.
- The public CPU core has an established test suite, and the most recent inspected GitHub Actions run for the documentation commits completed successfully.

These observations are evidence of design intent and implemented guards; they do not replace runtime or adversarial testing.

## Recommended implementation order

1. **P1:** move blocking LLM/VLM/Judge calls off the async event loop and add concurrency tests.
2. **P1:** replace per-request VLM subprocess/model loading with a resident worker and bounded queue.
3. **P1:** add a final-entry-point integration contract test job with mocks.
4. **P2:** bound scene cache/lock lifecycle.
5. **P2:** gradually replace import-time monkey patches with explicit dependency injection/app construction.
6. Before any public deployment, perform a separate authentication/session-ownership and deployment security review.

## Scope and limitations

This review inspected source files and GitHub Actions configuration through the GitHub repository interface. It did not clone or execute the final GPU application, install dependencies, load model weights, run a penetration test, audit every dependency, or independently reproduce the historical evaluation claims. Line references are relative to the audited `main` branch at the time of inspection.

No runtime implementation files were changed as part of this audit.
