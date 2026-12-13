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

    if free < 6000 * 1024**2:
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
            max_new_tokens=96 if scope == "scene" else 192,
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
