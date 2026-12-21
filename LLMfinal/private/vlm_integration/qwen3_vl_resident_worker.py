from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import sys
import time

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "private/models/Qwen3-VL-2B-Instruct"
LOCK = Path(__file__).resolve().parent / "gpu_inference.lock"
MAX_IMAGE_BYTES = 10 * 1024**2
MAX_IMAGE_PIXELS = 20_000_000


def load_runtime():
    import torch
    from PIL import Image
    from transformers import (
        AutoProcessor,
        Qwen3VLForConditionalGeneration,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")

    free, _total = torch.cuda.mem_get_info(0)
    if free < 6000 * 1024**2:
        raise RuntimeError("Insufficient GPU headroom")

    torch.cuda.set_per_process_memory_fraction(0.42, 0)

    started = time.monotonic()
    # Keep model/library startup chatter off stdout: stdout is the JSONL IPC
    # channel used by the parent API process.
    with contextlib.redirect_stdout(sys.stderr):
        processor = AutoProcessor.from_pretrained(
            str(MODEL),
            local_files_only=True,
        )
        model = Qwen3VLForConditionalGeneration.from_pretrained(
            str(MODEL),
            torch_dtype=torch.bfloat16,
            attn_implementation="sdpa",
            local_files_only=True,
        ).eval().to("cuda:0")
        torch.cuda.synchronize()

    return {
        "torch": torch,
        "Image": Image,
        "processor": processor,
        "model": model,
        "model_load_seconds": time.monotonic() - started,
    }


def observe(
    runtime,
    image_path: str,
    scope: str,
    profile: str = "standard",
) -> dict:
    torch = runtime["torch"]
    Image = runtime["Image"]
    processor = runtime["processor"]
    model = runtime["model"]

    if scope not in {"scene", "evidence"}:
        raise ValueError("Invalid analysis scope")
    if profile not in {"standard", "ocr_v2"}:
        raise ValueError("Invalid VLM request profile")
    if profile == "ocr_v2" and scope != "evidence":
        raise ValueError("OCR profile is evidence-only")

    resolved_path = Path(image_path).resolve()
    if not resolved_path.is_relative_to(ROOT):
        raise RuntimeError("Image outside project")

    if not resolved_path.is_file():
        raise RuntimeError("Image unavailable")
    if resolved_path.stat().st_size > MAX_IMAGE_BYTES:
        raise RuntimeError("Image exceeds size limit")

    with Image.open(resolved_path) as source:
        if source.format not in {"PNG", "JPEG"}:
            raise RuntimeError("Unsupported image format")
        if source.width * source.height > MAX_IMAGE_PIXELS:
            raise RuntimeError("Image dimensions too large")
        image = source.convert("RGB")

    if scope == "scene":
        image.thumbnail((896, 896))
        prompt = (
            "당신은 이미지의 외형을 묘사하는 관찰자입니다. "
            "반드시 자연스러운 한국어로만 답하세요. "
            "중국어, 한자, 일본어는 사용하지 마세요. "
            "이미지 전체에서 명확하게 보이는 큰 물체와 "
            "공간의 배치만 설명하세요. "
            "책상, 화면, 의자처럼 쉽게 식별할 수 있는 "
            "큰 물체도 실제로 보이는 경우에만 언급하세요. "
            "작은 소품이나 세부 장비는 식별하지 마세요. "
            "물체의 정확한 종류나 용도를 추측하지 마세요. "
            "글자, 숫자, 사람의 이름을 읽지 마세요. "
            "사건이나 사람의 행동을 추론하지 마세요. "
            "확실하지 않은 내용은 생략하세요. "
            "짧고 완전한 한국어 문장으로 "
            "한 줄씩 최대 두 문장만 작성하세요."
        )
        max_new_tokens = 96
    else:
        image.thumbnail((1024, 1024))
        if profile == "ocr_v2":
            prompt = (
                "이미지 속 기록 화면 또는 문서에서 "
                "실제로 읽을 수 있는 문자만 추출하세요. "
                "시간, 식별번호, 계정, 작업 또는 인증 결과를 "
                "우선 기록하세요. "
                "이름은 명확하게 읽히는 경우에만 기록하세요. "
                "보이지 않는 날짜나 정보는 추측하지 마세요. "
                "주변 물체는 설명하지 마세요. "
                "최대 네 줄로 작성하고 종료하세요. "
                "판독하기 어려운 정보는 생략하세요. "
                "범인이나 사건 원인을 판단하지 마세요."
            )
            max_new_tokens = 128
        else:
            prompt = (
                "이미지에 보이는 물체의 외형을 관찰하세요. "
                "실제로 보이는 형태, 색상, 표면과 상태만 "
                "한국어로 최대 세 문장으로 기록하세요. "
                "읽기 어려운 글자와 숫자는 추측하지 마세요. "
                "명확하게 보이는 글자가 없다면 "
                "문자에 관한 설명을 생략하세요. "
                "날짜와 시간 항목을 억지로 작성하지 마세요. "
                "물체의 용도나 이전 상태를 추측하지 마세요. "
                "사건 원인과 범인을 판단하지 마세요."
            )
            max_new_tokens = 192

    messages = [{
        "role": "user",
        "content": [
            {"type": "image", "image": image},
            {"type": "text", "text": prompt},
        ],
    }]

    rendered_prompt = processor.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )

    inputs = processor(
        text=[rendered_prompt],
        images=[image],
        return_tensors="pt",
    ).to("cuda:0")

    torch.cuda.reset_peak_memory_stats(0)
    started = time.monotonic()

    with torch.inference_mode():
        generated = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            repetition_penalty=1.15,
        )

    torch.cuda.synchronize()

    tokens = generated[0][inputs.input_ids.shape[1]:]
    answer = processor.decode(
        tokens,
        skip_special_tokens=True,
    ).strip()
    if not answer:
        raise RuntimeError("Empty VLM observation")

    eos = model.generation_config.eos_token_id
    eos_ids = eos if isinstance(eos, list) else [eos]
    finish_reason = (
        "stop"
        if int(tokens[-1]) in eos_ids
        else "length_or_other"
    )

    return {
        "provider": "local_qwen_vl",
        "model": "Qwen3-VL-2B-Instruct",
        "mode": "vlm",
        "actual_model": True,
        "scope": scope,
        "observation": answer,
        "verified_evidence": False,
        "certainty": "unverified",
        "image_size": list(image.size),
        "load_seconds": 0.0,
        "model_load_seconds": round(
            runtime["model_load_seconds"], 3
        ),
        "inference_seconds": round(
            time.monotonic() - started, 3
        ),
        "generated_tokens": len(tokens),
        "finish_reason": finish_reason,
        "gpu_peak_allocated_mib": round(
            torch.cuda.max_memory_allocated() / 1024**2
        ),
        "gpu_peak_reserved_mib": round(
            torch.cuda.max_memory_reserved() / 1024**2
        ),
    }


def write_message(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def set_parent_death_signal() -> None:
    """Exit the GPU worker if the API process that spawned it disappears."""
    import ctypes
    import os
    import signal

    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGTERM, 0, 0, 0) != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, "prctl(PR_SET_PDEATHSIG) failed")
    # Close the small race where the parent exits just before prctl is set.
    if os.getppid() == 1:
        raise RuntimeError("Parent API process already exited")


def serve() -> int:
    set_parent_death_signal()
    with LOCK.open("a") as lock:
        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            write_message({
                "type": "startup_error",
                "model_loaded": False,
                "error_type": "VLMWorkerBusy",
            })
            return 2

        try:
            runtime = load_runtime()
        except Exception as exc:
            write_message({
                "type": "startup_error",
                "model_loaded": False,
                "error_type": type(exc).__name__,
            })
            return 1

        write_message({
            "type": "ready",
            "model_loaded": True,
            "model_load_seconds": round(
                runtime["model_load_seconds"], 3
            ),
        })

        for line in sys.stdin:
            try:
                request = json.loads(line)
            except json.JSONDecodeError:
                write_message({
                    "id": None,
                    "ok": False,
                    "error_type": "InvalidRequest",
                })
                continue

            if request.get("command") == "shutdown":
                write_message({"type": "bye"})
                break

            request_id = request.get("id")
            try:
                if not isinstance(request_id, str) or len(request_id) != 32:
                    raise ValueError("Invalid request ID")
                with contextlib.redirect_stdout(sys.stderr):
                    result = observe(
                        runtime,
                        request.get("image_path", ""),
                        request.get("scope", ""),
                        request.get("profile", "standard"),
                    )
                result["worker_pid"] = os.getpid()
                write_message({
                    "id": request_id,
                    "ok": True,
                    "result": result,
                })
            except Exception as exc:
                write_message({
                    "id": request_id,
                    "ok": False,
                    "error_type": type(exc).__name__,
                })

    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Load Qwen3-VL once and serve JSONL requests until shutdown.",
    )
    args = parser.parse_args()
    if not args.serve:
        parser.error("--serve is required")
    return serve()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Diagnostics stay on stderr; stdout is reserved for protocol data.
        print(
            type(exc).__name__ + ": " + str(exc),
            file=sys.stderr,
        )
        raise
