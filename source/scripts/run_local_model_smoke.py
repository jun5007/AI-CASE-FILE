"""Offline smoke test for locally cached text and vision models.

This is a feasibility proxy, not a Qwen3-VL evaluation. It never downloads weights.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Transformers 5 may probe adapter metadata even with local_files_only=True.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.stdout.reconfigure(encoding="utf-8")

import torch
from PIL import Image
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    CLIPModel,
    CLIPProcessor,
)


ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "static" / "assets" / "ai-lab-scene.png"
TEXT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
VISION_MODEL = "openai/clip-vit-base-patch32"

CROPS = [
    ("usb_case", (0.035, 0.58, 0.36, 0.34)),
    ("workstation", (0.39, 0.21, 0.27, 0.30)),
    ("card_reader", (0.895, 0.20, 0.045, 0.14)),
    ("schedule", (0.755, 0.49, 0.20, 0.20)),
    ("broken_seal", (0.83, 0.67, 0.14, 0.23)),
]
LABELS = [
    "an open empty black USB storage case",
    "a computer workstation monitor and keyboard",
    "an electronic access card reader beside a door",
    "a printed maintenance schedule on a desk",
    "a broken red security seal on a cabinet",
]


def run_text() -> dict:
    tokenizer = AutoTokenizer.from_pretrained(TEXT_MODEL, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(TEXT_MODEL, local_files_only=True)
    messages = [
        {
            "role": "system",
            "content": (
                "너는 추리 게임의 수사 파트너다. 범인이나 정답을 직접 말하지 말고, "
                "사용자가 이미 발견한 증거를 비교하도록 한국어 한 문장 힌트만 제공한다."
            ),
        },
        {
            "role": "user",
            "content": (
                "22:43 USB 연결 기록과 22:41 출입 카드 기록을 발견했다. "
                "다음에 무엇을 확인해야 할까?"
            ),
        },
    ]
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    inputs = tokenizer(prompt, return_tensors="pt")
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=64,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
    answer = tokenizer.decode(
        output[0, inputs["input_ids"].shape[1] :], skip_special_tokens=True
    ).strip()
    return {"model": TEXT_MODEL, "answer": answer}


def run_vision() -> dict:
    image = Image.open(SCENE).convert("RGB")
    width, height = image.size
    crops = []
    expected = []
    for index, (name, (x, y, crop_width, crop_height)) in enumerate(CROPS):
        crops.append(
            image.crop(
                (
                    int(x * width),
                    int(y * height),
                    int((x + crop_width) * width),
                    int((y + crop_height) * height),
                )
            )
        )
        expected.append({"name": name, "label_index": index})

    processor = CLIPProcessor.from_pretrained(VISION_MODEL, local_files_only=True)
    model = CLIPModel.from_pretrained(VISION_MODEL, local_files_only=True)
    rows = []
    correct = 0
    with torch.inference_mode():
        for crop, truth in zip(crops, expected):
            inputs = processor(text=LABELS, images=crop, return_tensors="pt", padding=True)
            probabilities = model(**inputs).logits_per_image.softmax(dim=1)[0]
            predicted = int(probabilities.argmax().item())
            correct += int(predicted == truth["label_index"])
            rows.append(
                {
                    "crop": truth["name"],
                    "expected": LABELS[truth["label_index"]],
                    "predicted": LABELS[predicted],
                    "confidence": round(float(probabilities[predicted]), 4),
                    "correct": predicted == truth["label_index"],
                }
            )
    return {
        "model": VISION_MODEL,
        "top1_correct": correct,
        "total": len(rows),
        "rows": rows,
    }


if __name__ == "__main__":
    result = {
        "scope": "offline proxy smoke test; not Qwen3-VL",
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "text": run_text(),
        "vision": run_vision(),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
