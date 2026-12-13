import argparse
import fcntl
import json
import sys
import time

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "private/models/Qwen3-VL-2B-Instruct"
LOCK = Path(__file__).parent / "gpu_inference.lock"


def observe(image_path, scope):
    import torch
    from PIL import Image
    from transformers import (
        AutoProcessor,
        Qwen3VLForConditionalGeneration,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")

    free, total = torch.cuda.mem_get_info(0)

    if free < 6200 * 1024**2:
        raise RuntimeError("Insufficient GPU headroom")

    torch.cuda.set_per_process_memory_fraction(0.42, 0)
    torch.cuda.reset_peak_memory_stats(0)

    image_path = Path(image_path).resolve()

    if not image_path.is_relative_to(ROOT):
        raise RuntimeError("Image outside project")

    if image_path.stat().st_size > 10 * 1024**2:
        raise RuntimeError("Image exceeds size limit")

    with Image.open(image_path) as source:
        if source.format not in {"PNG", "JPEG"}:
            raise RuntimeError("Unsupported image format")

        if source.width * source.height > 20_000_000:
            raise RuntimeError("Image dimensions too large")

        image = source.convert("RGB")

    if scope == "scene":
        image.thumbnail((896, 896))
    else:
        image.thumbnail((1024, 1024))

    if scope == "scene":
        prompt = (
            "당신은 시각 관찰 AI입니다. "
            "이미지에 실제로 보이는 전체 공간을 "
            "한국어 4개의 짧은 문장으로 설명하세요. "
            "왼쪽, 중앙, 오른쪽, 전체 분위기 순서로 "
            "각각 한 문장만 작성하세요. "
            "물체의 용도나 사건 원인은 설명하지 마세요. "
            "범인과 범행을 추측하지 마세요. "
            "확실하지 않은 정보는 생략하세요."
        )
    else:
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

    load_start = time.monotonic()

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

    load_seconds = time.monotonic() - load_start

    messages = [{
        "role": "user",
        "content": [
            {"type": "image", "image": image},
            {"type": "text", "text": prompt},
        ],
    }]

    text = processor.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )

    inputs = processor(
        text=[text],
        images=[image],
        return_tensors="pt",
    ).to("cuda:0")

    start = time.monotonic()

    with torch.inference_mode():
        generated = model.generate(
            **inputs,
            max_new_tokens=256 if scope == "scene" else 128,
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
        "load_seconds": round(load_seconds, 3),
        "inference_seconds": round(
            time.monotonic() - start, 3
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


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--image", required=True)
    parser.add_argument(
        "--scope",
        choices=["scene", "evidence"],
        required=True,
    )

    args = parser.parse_args()

    with LOCK.open("a") as lock:
        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            raise RuntimeError("VLM worker busy")

        result = observe(args.image, args.scope)

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            json.dumps({
                "status": "error",
                "actual_model": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
            }, ensure_ascii=False),
            file=sys.stderr,
        )
        sys.exit(1)
