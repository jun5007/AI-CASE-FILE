# Final Game Runtime Acceptance Checklist

Date: 2026-12-21  
Target branch: `feat/resident-vlm-worker`  
Status: **acceptance procedure prepared; independent NVIDIA game run not yet performed**

## 1. What this checklist proves

Use this checklist only after the real-model GPU smoke test has passed. It validates the launched final application, not just the isolated VLM worker. Record the exact runtime directory, Git commit, GPU, driver, CUDA/PyTorch versions, and test outcome.

This procedure does not treat an HTTP 200 response, model status flag, or generated text alone as proof of semantic correctness.

## 2. Preflight

From the repository root, create a new runtime outside the checkout and follow the commands in [GETTING_STARTED](../GETTING_STARTED.md):

```bash
git lfs pull
cd LLMfinal
export RUNTIME="$HOME/AI_CASE_FILE_RUNTIME"
python3.12 reproducibility/prepare_runtime.py --runtime-root "$RUNTIME"
bash reproducibility/setup_linux_runtime.sh "$RUNTIME"
```

Confirm the preparation output says:

- runtime file preparation passed;
- all three GGUF adapters passed SHA-256 verification;
- all three base-model files passed SHA-256 verification;
- both Python environments pass `pip check`;
- CUDA is available to `.venv-train`.

Do not use a runtime directory that contains a previous experiment's sessions, logs, or model files. Keep the prepared runtime and its authentication files accessible only to the account that runs the game.

## 3. Resident VLM GPU smoke test

Before launching the game, close other GPU-heavy processes and run:

```bash
python3.12 reproducibility/validate_resident_vlm_gpu.py \
  --runtime-root "$RUNTIME" \
  --report "$RUNTIME/resident-vlm-gpu-report.json"
```

Then run the optional queue test:

```bash
python3.12 reproducibility/validate_resident_vlm_gpu.py \
  --runtime-root "$RUNTIME" \
  --stress-queue \
  --report "$RUNTIME/resident-vlm-gpu-stress-report.json"
```

Both must exit with code 0. Preserve the JSON reports. The smoke test uses a generated synthetic image and does not launch or modify a game session.

## 4. Launch the actual final game

```bash
bash reproducibility/launch_final_game.sh "$RUNTIME"
```

Open `http://127.0.0.1:8785` on the same machine or through an authenticated local tunnel. Do not change the bind address to `0.0.0.0` for this test.

### Startup checks

- `GET /api/health` returns HTTP 200 and `status: "ok"`.
- `GET /api/release-status` reports the final release configuration.
- `GET /api/final-vlm-status` reports the intended scene/object/OCR transport configuration.
- `GET /api/final-recovery-status` reports the resident worker status and recovery revision.
- The frontend loads without missing static assets.
- The LLM, embedding and game server processes remain alive; their logs show no startup failure.

The resident worker may correctly show `not_started` before the first image request. After the first VLM request, it should show a live worker and a loaded model.

## 5. Gameplay checks

Use a fresh session and the normal browser interface. Do not use hidden case-answer files to guide the play-through.

| Check | Action | Acceptance evidence |
|---|---|---|
| Case/session | Open a case and start a new session | A session is created and the case briefing, suspects and evidence interface load |
| Deterministic discovery | Inspect a visible hotspot, then inspect it again | First visit records the evidence; repeat does not create a duplicate discovery |
| Non-hotspot | Inspect an unrelated area | No new evidence is unlocked |
| Scene observation | Request a scene overview | A scene observation is returned or a clearly retryable/unavailable state is shown; it never unlocks evidence or changes the verdict |
| Evidence VLM | Inspect a visual evidence item | The visual description is returned as unverified observation, not authoritative fact |
| OCR | Inspect an evidence item with legible text | Only readable text is extracted; unreadable fields are omitted rather than guessed |
| Suspect dialogue | Ask a suspect about their own account | The response completes; references remain within the session's discovered evidence and the permitted character context |
| Detective support | Ask for a hint or reasoning assistance | The advice distinguishes known facts from hypotheses and does not expose undiscovered evidence |
| Investigation memory | Ask a follow-up about an earlier statement in the same session | The relevant dialogue context is recalled without treating memory as evidence |
| Report/Judge | Submit a reasoned report after gathering evidence | Report is stored; Judge feedback is returned when available and cannot change the deterministic score or verdict |
| Verdict gate | Try to request hidden truth/timeline before authorization, then complete the required solve path | Hidden truth is not exposed early; it is revealed only through the existing authorized verdict flow |
| Persistence | Restart the game process and reopen the session | The session can be restored from the configured session store |

For each row, record PASS/FAIL, the session identifier (or a redacted suffix), and a timestamp. Do not put API keys, full private model paths, or generated case answers into public artifacts.

## 6. Concurrency and responsiveness

- During a deliberately slow VLM request, call `GET /api/health` concurrently. Health should remain responsive; it must not wait for model generation.
- Run the VLM queue stress check separately from ordinary gameplay. Confirm that overload is retryable and does not corrupt the active session.
- When the inspect API returns HTTP 503, verify the response contains `Retry-After: 2` and the deterministic evidence discovery already recorded by the engine remains persisted.
- Confirm scene, evidence and OCR requests use the same resident worker PID. Model loading should occur once per worker lifetime, not once per image.
- Check `nvidia-smi` during the actual game run, not only during the isolated smoke test. The LLM model may already occupy GPU memory when the VLM worker starts.

Do not run queue saturation while another unrelated process is using the same `gpu_inference.lock`.

## 7. Shutdown and evidence package

Stop the launcher with Ctrl+C. Confirm all three servers and the resident VLM child process exit, and the GPU lock can be acquired again. Inspect:

- `$RUNTIME/runtime_logs/llm.log`
- `$RUNTIME/runtime_logs/embedding.log`
- `$RUNTIME/runtime_logs/game.log`
- the two GPU smoke-test JSON reports
- the sanitized test table from section 5

Remove test sessions and temporary runtime data according to the project's retention policy. Keep secrets and any case-sensitive artifacts out of public GitHub Actions artifacts.

## 8. Overall acceptance decision

Mark the final game runtime as **PASS** only when:

1. Preparation and model hash checks pass.
2. Both resident VLM GPU smoke tests pass on the target machine.
3. All applicable gameplay checks in section 5 pass.
4. Concurrency, retry, persistence, and shutdown checks pass.
5. The run's hardware/software versions and logs are recorded.

A CPU CI pass is evidence of source/test correctness only. A VLM smoke-test pass is evidence of model/process/GPU integration only. Neither alone proves full gameplay acceptance or semantic accuracy.

## 9. Current verification status

At the time this checklist was committed:

- PR #1 CPU suite: **440 passed**, one dependency deprecation warning.
- PR #1 submission-file/hash/metadata job: **passed**.
- PR #2 CPU suite: **449 passed**, one dependency deprecation warning.
- PR #2 submission-file/hash/metadata job: **passed**.
- Real NVIDIA/Qwen3-VL GPU inference: **not run in this environment**.
- Actual final-game end-to-end gameplay acceptance: **not run**.

These last two items require the prepared target Linux/NVIDIA machine and must not be inferred from GitHub-hosted CPU CI.
