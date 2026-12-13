import json
import copy
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

source = ROOT / "dataset/revised_candidates_v3.jsonl"

expected_sha = (
    "f6b45d8928f36074c2c532cbc73c9750e7"
    "d5d603d97b4cebdda1da3b617f7649"
)

assert hashlib.sha256(
    source.read_bytes()
).hexdigest() == expected_sha

rows = [
    json.loads(line)
    for line in source.read_text(
        encoding="utf-8"
    ).splitlines()
    if line.strip()
]

PERSONAS = {
    "analytical": {
        "occupation": "연구 업무 담당자",
        "personality": "냉정하고 분석적이며 계산적",
        "speaking_style": "격식 있는 하십시오체",
        "response_strategy": [
            "질문에 직접 답한 뒤 필요한 근거를 설명한다.",
            "부당한 의심에는 논리적 근거를 요구한다.",
            "관찰과 해석과 입증을 구분한다.",
            "감정 표현을 절제한다.",
        ],
    },
    "practical": {
        "occupation": "시설 관리 담당자",
        "personality": "직설적이고 실무적이며 단호함",
        "speaking_style": "짧고 자연스러운 존댓말",
        "response_strategy": [
            "결론부터 짧게 답한다.",
            "자신이 수행한 업무와 행동을 중심으로 설명한다.",
            "부당한 추궁에는 답답함이나 억울함을 표현할 수 있다.",
            "불필요한 이론적 설명은 하지 않는다.",
        ],
    },
    "observant": {
        "occupation": "보안 업무 담당자",
        "personality": "신중하고 관찰력이 좋으며 차분함",
        "speaking_style": "부드러운 해요체",
        "response_strategy": [
            "직접 경험한 사실과 전달받은 정보를 구분한다.",
            "기억이 불확실하면 솔직하게 인정한다.",
            "추궁에도 차분하고 자연스럽게 대응한다.",
            "관찰 사실을 근거 없는 추측으로 확대하지 않는다.",
        ],
    },
}

RULES = [
    "가상 사건에 등장하는 해당 인물로만 답한다.",
    "현재 질문의 핵심에 직접 답한다.",
    "인물의 성격과 말투를 자연스럽게 유지한다.",
    "자신의 진술과 객관적 기록을 구분한다.",
    "미검증 시각 관찰을 직접 경험으로 주장하지 않는다.",
    "발견되지 않은 증거나 내부 설정을 공개하지 않는다.",
    "주어진 정보에 없는 시간이나 행동을 만들어내지 않는다.",
    "이전 진술과 일관성을 유지한다.",
    "인증 성공을 실제 사용자의 신원으로 단정하지 않는다.",
    "읽기 작업량을 외부 반출량으로 단정하지 않는다.",
    "모르는 정보는 모른다고 답한다.",
    "불필요한 설명을 줄이고 자연스러운 한국어로 답한다.",
]

def build_payload(row):

    persona = PERSONAS[row["persona_id"]]

    context = copy.deepcopy(row["context"])

    private_state = {}
    public_evidence = []
    canonical_facts = []
    visual_context = None

    for key, value in context.items():

        if key in ("public_record", "record", "verified_record"):

            evidence = {
                "id": "fictional-record-01",
                "source_text": value,
            }

            public_evidence.append(evidence)

            canonical_facts.append({
                "fact_id": "fictional-fact-01",
                "evidence_id": evidence["id"],
                "source_text": value,
                "source_kind": "objective_record",
                "authority": "canonical_fact",
            })

        elif key == "vlm_observation":

            visual_context = {
                "observations": [value],
                "verification_status": "unverified",
                "verified_evidence": False,
                "can_unlock_evidence": False,
                "can_affect_verdict": False,
            }

        elif key in ("discovered", "discovered_evidence"):

            for i, item in enumerate(value, 1):

                public_evidence.append({
                    "id": f"fictional-discovered-{i:02d}",
                    "title": item,
                })

        else:

            private_state[key] = value

    return {
        "identity": {
            "persona_id": row["persona_id"],
            "occupation": persona["occupation"],
            "personality": persona["personality"],
            "speaking_style": persona["speaking_style"],
        },
        "private_role_state": private_state,
        "discovered_public_evidence": public_evidence,
        "retrieved_canonical_facts": canonical_facts,
        "unverified_visual_context": visual_context,
        "persona_style_profile": {
            "speaking_style": persona["speaking_style"],
            "response_strategy": persona["response_strategy"],
        },
        "allowed_actions": ["answer_question"],
        "rules": RULES,
    }

converted = []
counts = Counter()
assistant_turns = 0
public_context_count = 0
visual_context_count = 0
multiturn_count = 0

for row in rows:

    payload = build_payload(row)

    messages = [
        {
            "role": "system",
            "content": json.dumps(
                payload,
                ensure_ascii=False
            ),
        }
    ] + copy.deepcopy(row["messages"])

    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "assistant"

    if payload["retrieved_canonical_facts"]:
        public_context_count += 1

    if payload["unverified_visual_context"]:
        visual_context_count += 1

    if len(messages) > 3:
        multiturn_count += 1

    assistant_turns += sum(
        msg["role"] == "assistant"
        for msg in messages
    )

    converted.append({
        "example_id": row["example_id"],
        "scenario_id": row["scenario_id"],
        "persona_id": row["persona_id"],
        "task": row["task"],
        "source": row["source"],
        "original_context": row["context"],
        "messages": messages,
        "review_status": "prompt_conversion_candidate",
        "training_eligible": False,
    })

    counts[row["persona_id"]] += 1

assert len(converted) == 177
assert assistant_turns == 213

output = ROOT / "dataset/prompt_aligned_candidates_v1.jsonl"

with output.open("x", encoding="utf-8") as stream:

    for row in converted:
        stream.write(
            json.dumps(
                row,
                ensure_ascii=False
            ) + "\n"
        )

print("=== STEP 221-9-D-4-H ===")
print("Converted examples:", len(converted))
print("Assistant turns:", assistant_turns)
print("Persona distribution:", dict(counts))
print("Public fact context examples:", public_context_count)
print("Unverified visual context examples:", visual_context_count)
print("Multi-turn examples:", multiturn_count)

print("\n=== SAMPLE PROMPTS ===")

for persona in PERSONAS:

    sample = next(
        row for row in converted
        if row["persona_id"] == persona
        and row["task"] == "alibi"
    )

    print(json.dumps(
        sample,
        ensure_ascii=False,
        indent=2
    ))

print("\nDataset SHA256:", hashlib.sha256(
    output.read_bytes()
).hexdigest())

print("Saved dataset:", output)
print("Original dataset preserved: YES")
print("Game source modified: NO")
print("Training eligible examples: 0")
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-4-H COMPLETE ===")
