import json
import re
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent

PERSONAS = {
    "analytical",
    "practical",
    "observant",
}

rows = []

# 1. Basic persona examples
seeds = json.loads(
    (ROOT / "review_candidates_v1.json")
    .read_text(encoding="utf-8")
)

for i, seed in enumerate(seeds, 1):

    for persona, answer in seed["answers"].items():

        rows.append({
            "example_id": f"SEED{i:03d}-{persona}",
            "scenario_id": f"SEED{i:03d}",
            "persona_id": persona,
            "task": seed["task"],
            "context": {},
            "messages": [
                {
                    "role": "user",
                    "content": seed["question"],
                },
                {
                    "role": "assistant",
                    "content": answer,
                },
            ],
            "source": "original_synthetic_seed",
            "review_status": "pending",
        })

# 2. Scenario-based examples
for line in (
    ROOT / "scenario_candidates_v1.jsonl"
).read_text(encoding="utf-8").splitlines():

    row = json.loads(line)

    question = row.pop("question")
    answer = row.pop("answer")

    row["messages"] = [
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ]

    rows.append(row)

# 3. Multi-turn examples
for line in (
    ROOT / "multiturn_candidates_v1.jsonl"
).read_text(encoding="utf-8").splitlines():

    rows.append(json.loads(line))

assert len(rows) == 138

assert len({
    row["example_id"] for row in rows
}) == len(rows)

counts = Counter()
tasks = Counter()
turns = Counter()
endings = {}
warnings = []
answers = []

for row in rows:

    persona = row["persona_id"]

    assert persona in PERSONAS

    counts[persona] += 1
    tasks[row["task"]] += 1

    messages = row["messages"]

    assert len(messages) % 2 == 0

    for i, message in enumerate(messages):

        expected = (
            "user" if i % 2 == 0 else "assistant"
        )

        assert message["role"] == expected
        assert message["content"].strip()

        if expected != "assistant":
            continue

        answer = message["content"].strip()

        answers.append(answer)
        turns[persona] += 1

        stats = endings.setdefault(
            persona, Counter()
        )

        sentences = [
            part.strip()
            for part in re.split(r"[.!?。！？]+", answer)
            if part.strip()
        ]

        for sentence in sentences:

            if re.search(
                r"(?:습니다|입니다|습니까|십시오|합니다)$",
                sentence,
            ):
                stats["formal"] += 1
                ending = "formal"

            elif re.search(r"요$", sentence):
                stats["haeyo"] += 1
                ending = "haeyo"

            else:
                stats["other"] += 1
                ending = "other"

            if persona == "analytical" and ending == "haeyo":
                warnings.append({
                    "id": row["example_id"],
                    "type": "analytical_haeyo",
                    "text": sentence,
                })

            if persona == "observant" and ending == "formal":
                warnings.append({
                    "id": row["example_id"],
                    "type": "observant_formal",
                    "text": sentence,
                })

        if re.search(
            r"윤서진|박민호|최하린|AI-USB-17|YS-04",
            answer,
        ):
            warnings.append({
                "id": row["example_id"],
                "type": "actual_case_reference",
            })

duplicates = {
    answer: count
    for answer, count in Counter(answers).items()
    if count > 1
}

assert sum(turns.values()) == 174

output = ROOT / "merged_candidates_v1.jsonl"

with output.open("x", encoding="utf-8") as stream:

    for row in rows:
        stream.write(
            json.dumps(row, ensure_ascii=False)
            + "\n"
        )

report = {
    "candidate_examples": len(rows),
    "assistant_turns": sum(turns.values()),
    "persona_examples": dict(counts),
    "persona_assistant_turns": dict(turns),
    "task_distribution": dict(tasks),
    "sentence_endings": {
        key: dict(value)
        for key, value in endings.items()
    },
    "unique_answers": len(set(answers)),
    "duplicate_answers": duplicates,
    "style_warnings": warnings,
    "dataset_sha256": hashlib.sha256(
        output.read_bytes()
    ).hexdigest(),
    "semantic_review_completed": False,
    "training_authorized": False,
}

review_file = (
    ROOT.parent / "reviews"
    / "candidate_audit_v1.json"
)

with review_file.open("x", encoding="utf-8") as stream:
    json.dump(
        report,
        stream,
        ensure_ascii=False,
        indent=2,
    )

print("=== STEP 221-9-D-2-G ===")

print(json.dumps(
    report,
    ensure_ascii=False,
    indent=2,
))

print("Merged dataset:", output)
print("Audit report:", review_file)
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-2-G COMPLETE ===")
