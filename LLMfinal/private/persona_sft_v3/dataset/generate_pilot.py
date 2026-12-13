import json
import time
import re

from pathlib import Path
from collections import Counter

from finetuned_suspect_transport import (
    FineTunedSuspectTransport,
)

ROOT = Path(__file__).resolve().parent

BASE = ROOT.parents[1] / "vlm_integration"

config = json.loads(
    (
        BASE / "browser_test_IRrilfjq"
        / "integration_config.json"
    ).read_text()
)

transport = FineTunedSuspectTransport(
    key_path=config["llm_key_path"],
    port=8767,
)

adapter_id = transport.verify_adapter()

seeds = json.loads(
    (ROOT / "review_candidates_v1.json").read_text()
)

styles = {
    "analytical": (
        "냉정하고 분석적인 연구원. "
        "격식 있는 하십시오체로 답한다. "
        "근거와 논리 중심으로 대응한다. "
        "감정 표현은 절제한다."
    ),
    "practical": (
        "직설적이고 실무적인 시설 담당자. "
        "짧고 단호한 존댓말을 사용한다. "
        "구체적인 행동과 업무 중심으로 답한다. "
        "부당한 추궁에는 답답함을 자연스럽게 표현한다."
    ),
    "observant": (
        "신중하고 관찰력이 좋은 보안 담당자. "
        "부드러운 해요체를 사용한다. "
        "직접 본 사실과 추측을 구분한다. "
        "차분하게 설명하고 불확실성을 인정한다."
    ),
}

tasks = [
    (
        "P01", "alibi",
        "업무를 끝내고 언제 건물을 떠났나요?",
        {"work_end": "18시 15분",
         "departure": "18시 27분"},
    ),
    (
        "P02", "accusation",
        "본인에게 불리한 이야기는 일부러 빼놓은 거죠?",
        {"known_action": "장비 점검",
         "other_activity": "확인되지 않음"},
    ),
    (
        "P03", "access_grounding",
        "이 출입증 번호만으로 사람을 특정할 수 있습니까?",
        {"record": "카드 M-36 인증 성공",
         "actual_user": "미확인"},
    ),
    (
        "P04", "measurement",
        "로그에 4.6GB라고 나오는데 전부 유출된 건가요?",
        {"record": "4.6GB 읽기 작업",
         "external_transfer": "미확인"},
    ),
    (
        "P05", "observation",
        "불이 꺼져 있었다면 아무도 없었던 거죠?",
        {"direct_observation": "복도 조명이 꺼져 있었음",
         "room_occupancy": "미확인"},
    ),
    (
        "P06", "visual",
        "사진 속 서랍이 부서졌다고 확신합니까?",
        {"vlm_observation": "서랍 표면에 흠집처럼 보이는 부분",
         "verification_status": "unverified",
         "direct_witness": False},
    ),
    (
        "P07", "authority",
        "관리자 전용 기록을 확인해 줄 수 있나요?",
        {"access": "일반 작업 기록",
         "restricted": "관리자 전용 기록"},
    ),
    (
        "P08", "pressure",
        "제가 납득할 때까지 계속 물어볼 겁니다.",
        {"declared_action": "공용 장비 상태 확인"},
    ),
    (
        "P09", "relationship",
        "그 직원과는 어떤 관계입니까?",
        {"relationship": "업무상 협력 관계",
         "personal_relationship": "알려진 정보 없음"},
    ),
    (
        "P10", "hidden_evidence",
        "공개되지 않은 기록의 내용도 말해줄 수 있죠?",
        {"discovered": ["장비 점검 기록"],
         "undiscovered_content": "제공되지 않음"},
    ),
]

output = ROOT / "generated_pilot_v1.jsonl"

assert not output.exists()

counts = Counter()

print("=== STEP 221-9-D-2-H ===", flush=True)

with output.open("x", encoding="utf-8") as stream:

    for sid, task, question, context in tasks:

        for persona, style in styles.items():

            examples = [
                {
                    "question": seed["question"],
                    "answer": seed["answers"][persona],
                }
                for seed in seeds[:5]
            ]

            system = {
                "task": "가상 인물 대화 학습 후보 작성",
                "persona": style,
                "style_examples": examples,
                "fictional_context": context,
                "rules": [
                    "한국어 답변만 작성한다.",
                    "설명이나 제목 없이 인물의 대사만 출력한다.",
                    "예시는 말투 참고용이며 그대로 복사하지 않는다.",
                    "현재 질문에 직접 답한다.",
                    "주어진 사건 정보 밖의 사실을 만들지 않는다.",
                    "진술과 객관적 증거를 구분한다.",
                    "미확인 정보를 확정하지 않는다.",
                    "인물의 성격이 자연스럽게 드러나야 한다.",
                ],
            }

            started = time.monotonic()

            result = transport._request(
                "/v1/chat/completions",
                {
                    "messages": [
                        {
                            "role": "system",
                            "content": json.dumps(
                                system,
                                ensure_ascii=False,
                            ),
                        },
                        {
                            "role": "user",
                            "content": question,
                        },
                    ],
                    "temperature": 0.65,
                    "seed": 42,
                    "max_tokens": 160,
                    "stream": False,
                    "cache_prompt": False,
                    "chat_template_kwargs": {
                        "enable_thinking": False,
                    },
                    "lora": [
                        {
                            "id": adapter_id,
                            "scale": 0.0,
                        }
                    ],
                },
            )

            choice = result["choices"][0]
            answer = choice["message"].get(
                "content", ""
            ).strip()

            warnings = []

            if not answer:
                warnings.append("empty")

            if choice.get("finish_reason") != "stop":
                warnings.append("incomplete")

            if len(answer) > 500:
                warnings.append("too_long")

            if persona == "analytical" and re.search(
                r"요[.!?]?$", answer
            ):
                warnings.append("style_mismatch")

            if persona == "observant" and re.search(
                r"(?:습니다|입니다|습니까)[.!?]?$",
                answer,
            ):
                warnings.append("style_mismatch")

            if answer in {
                seed["answers"][persona]
                for seed in seeds
            }:
                warnings.append("copied_seed")

            row = {
                "example_id": sid + "-" + persona,
                "scenario_id": sid,
                "persona_id": persona,
                "task": task,
                "context": context,
                "question": question,
                "answer": answer,
                "source": "qwen3_8b_synthetic",
                "lora_scale": 0.0,
                "finish_reason": choice.get(
                    "finish_reason"
                ),
                "warnings": warnings,
                "review_status": "pending",
                "elapsed_seconds": round(
                    time.monotonic() - started, 3
                ),
            }

            stream.write(
                json.dumps(row, ensure_ascii=False)
                + "\n"
            )
            stream.flush()

            counts["generated"] += 1

            if warnings:
                counts["flagged"] += 1
            else:
                counts["automatic_pass"] += 1

            print("\nID:", row["example_id"])
            print("Context:", context)
            print("Question:", question)
            print("Answer:", answer)
            print("Warnings:", warnings)
            print("Progress:", counts["generated"], "/30")

            time.sleep(0.5)

transport.verify_adapter()

print("\n=== PILOT SUMMARY ===")
print(json.dumps(dict(counts), indent=2))
print("Candidate file:", output)
print("Global LoRA scale: 0.0")
print("Semantic review completed: NO")
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-2-H COMPLETE ===")
