from __future__ import annotations

import argparse
import json
import os
import time

from ai_case_file.engine import InvestigationEngine
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.repository import load_case


CLAIM = "윤서진이 22시 41분에 연구실에 들어왔으니 범인이라고 생각합니다."
DISCOVERED = ["ev_usb_case", "ev_usb_log", "ev_access_log"]


def run(mode: str) -> dict:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    session.discovered_evidence = list(DISCOVERED)
    service = GenerativeAssistant()
    service.provider = "rules"
    service.mentor_provider = "local_transformers"
    service.local_files_only = True
    messages = service.build_mentor_question_prompt(CLAIM, session, case)
    if mode == "single_field":
        messages = [dict(item) for item in messages]
        messages[0]["content"] += (
            ' 출력은 정확히 {"question":"질문 한 문장"} 형식의 JSON 객체 하나로 제한한다.'
        )

    from transformers import AutoModelForCausalLM, AutoTokenizer

    process_started = time.perf_counter()
    started = time.perf_counter()
    service._tokenizer = AutoTokenizer.from_pretrained(
        service.model_id, local_files_only=True
    )
    tokenizer_load_ms = round((time.perf_counter() - started) * 1000)
    started = time.perf_counter()
    service._model = AutoModelForCausalLM.from_pretrained(
        service.model_id, local_files_only=True, dtype="auto"
    )
    service._model.eval()
    model_load_ms = round((time.perf_counter() - started) * 1000)

    rendered_prompt = service._tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    input_tokens = len(service._tokenizer(rendered_prompt).input_ids)
    started = time.perf_counter()
    raw = service._generate_text(
        messages,
        max_new_tokens=service.mentor_max_new_tokens,
        max_time=service.mentor_max_seconds,
    )
    generation_ms = round((time.perf_counter() - started) * 1000)
    output_tokens = len(
        service._tokenizer(raw, add_special_tokens=False).input_ids
    )

    format_success = False
    validation_error = None
    validated_question = None
    try:
        if mode == "single_field":
            parsed = json.loads(raw)
            if not isinstance(parsed, dict) or set(parsed) != {"question"}:
                raise ValueError("single-field JSON keys do not match")
            candidate = parsed["question"]
            if not isinstance(candidate, str):
                raise ValueError("question field is not a string")
        else:
            candidate = raw
        validated_question = service._validate_mentor_question(
            candidate, CLAIM, session, case
        )
        format_success = True
    except Exception as exc:
        validation_error = str(exc)

    return {
        "mode": mode,
        "model": service.model_id,
        "device": "cpu",
        "local_files_only": True,
        "model_reused": False,
        "claim": CLAIM,
        "discovered_evidence": DISCOVERED,
        "messages": messages,
        "prompt_characters": len(rendered_prompt),
        "input_tokens": input_tokens,
        "max_output_tokens": service.mentor_max_new_tokens,
        "generation_max_seconds": service.mentor_max_seconds,
        "settings": {
            "do_sample": False,
            "repetition_penalty": 1.08,
        },
        "tokenizer_load_ms": tokenizer_load_ms,
        "model_load_ms": model_load_ms,
        "generation_ms": generation_ms,
        "process_elapsed_ms": round((time.perf_counter() - process_started) * 1000),
        "raw_response": raw,
        "output_tokens": output_tokens,
        "format_success": format_success,
        "validated_question": validated_question,
        "validation_error": validation_error,
        "human_quality_status": "NOT_REVIEWED",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("plain", "single_field"), required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.mode), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
