# Resident Qwen3-VL — Linux/NVIDIA GPU Smoke Test

Date: 2026-12-21  
Branch: feat/resident-vlm-worker  
Status: **test script and CPU-side checks added; actual GPU run not performed here**

## Purpose

Run a small real-model inference check against a prepared Linux/NVIDIA runtime without launching the game, LLM server, embedding server, or changing game/session data.

The test drives the same ResidentVLMClient and worker that the final runtime uses. It sends a generated synthetic image through three profiles:

1. Scene / standard
2. Evidence / standard
3. Evidence / OCR-v2

The script reports the worker PID, model-load time, inference time, generated tokens, GPU peak allocated/reserved memory, validator status, and shutdown/lock-release state.

## Preconditions

- A prepared runtime created using reproducibility/prepare_runtime.py.
- Linux with a working NVIDIA driver and nvidia-smi.
- Runtime Python at .venv-train/bin/python with the pinned CUDA-enabled PyTorch and required Transformers/Pillow dependencies.
- Qwen3-VL-2B-Instruct files under private/models/Qwen3-VL-2B-Instruct, including config.json and model.safetensors.
- private/vlm_runtime_deps present.
- At least 6000 MiB free GPU memory on visible GPU 0.
- No other process using the same project's private/vlm_integration/gpu_inference.lock.

Do not run this smoke test concurrently with the final game launcher or another inference process using the same GPU lock. Close other GPU-heavy jobs first.

## Run

From the repository root:

    python3.12 LLMfinal/reproducibility/validate_resident_vlm_gpu.py \
      --runtime-root /absolute/path/to/prepared-runtime \
      --report /absolute/path/to/resident-vlm-gpu-report.json

To additionally verify a real GPU queue saturation and retryable backpressure response, append `--stress-queue`:

    python3.12 LLMfinal/reproducibility/validate_resident_vlm_gpu.py \
      --runtime-root /absolute/path/to/prepared-runtime \
      --stress-queue \
      --report /absolute/path/to/resident-vlm-gpu-report.json

The script sets CUDA_VISIBLE_DEVICES=0 and HF_HUB_OFFLINE=1 / TRANSFORMERS_OFFLINE=1 for its worker. It does not download packages or model weights.

## Optional GitHub Actions execution

The repository also includes .github/workflows/gpu-resident-vlm-smoke.yml. It is a manual workflow and deliberately requires a self-hosted runner with these labels:

- self-hosted
- linux
- x64
- gpu

A standard GitHub-hosted runner is not used because this workflow must access the real NVIDIA device and the prepared local model files.

To use it:

1. Register a Linux/NVIDIA machine as a repository self-hosted Actions runner using GitHub repository Settings → Actions → Runners. Keep the runner service account restricted to the prepared runtime directory.
2. Add the custom label gpu to that runner. Confirm nvidia-smi works under the runner service account.
3. Merge this workflow into the repository's default branch. GitHub only exposes workflow_dispatch workflows from the default branch.
4. Open Actions → Resident VLM GPU smoke test → Run workflow. Supply the absolute runtime_root on that runner and optionally enable stress_queue.
5. Download the resident-vlm-gpu-smoke artifact. It contains the JSON report when the test completes and the execution log.

The self-hosted runner is not registered or controlled by this change. The workflow cannot run until the repository owner registers a suitable runner and the workflow is present on the default branch.

For a direct local run, use the command in the previous section; no GitHub runner is required.

## PASS criteria

The script exits with code 0 only when all of the following are true:

- PyTorch reports CUDA available and at least 6000 MiB free at preflight.
- Real Qwen3-VL inference returns a non-empty observation for all three profiles.
- All outputs identify the expected model and keep verified_evidence=false.
- All three requests report the same worker PID.
- Without `--stress-queue`, client status reports worker_starts=1, requests_completed=3, requests_failed=0, queue_depth=0 and model_loaded=true.
- With `--stress-queue`, all accepted requests must complete on the same worker, at least one request must receive retryable queue-full backpressure, and the completed counter must equal the number accepted.
- Per-request model load_seconds is zero; model loading is recorded once at worker startup.
- GPU allocation/reservation metrics are present and consistent.
- Closing the client terminates the worker and releases the GPU inference lock.

Validator statuses are recorded for review but do not turn a structurally successful smoke run into a semantic-quality certification. The VLM output remains unverified.

## What this does not prove

This is a model/process/GPU integration smoke test, not a complete game test. It does not prove semantic accuracy, game endpoint correctness, throughput under real users, concurrency behavior under prolonged load, verdict security across every route, or performance compared with the old worker.

After this passes, run the exact launcher separately and manually exercise one evidence investigation, one scene observation, one OCR-capable evidence item, one report, and one verdict. Keep the launcher bound to localhost as currently configured.

## Safety and evidence handling

The fixture is generated in memory and no case image, user image, secret, or session is used. The optional JSON report contains timing, validator metadata, model/device details, and process metrics, but no generated observation text or image payload. Store the report only in an access-controlled location if device details are considered operationally sensitive.

A successful local run is evidence for that exact runtime/GPU combination only. It must not be described as a verified run on other hardware.
