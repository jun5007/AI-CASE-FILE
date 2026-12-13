import json
import re
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent

SOURCES = [
    "merged_candidates_v1.jsonl",
    "corpus_dialogues_batch01.jsonl",
]

rows = []

for filename in SOURCES:

    path = ROOT / filename

    for line in path.read_text(
        encoding="utf-8"
    ).splitlines():

        if line.strip():
            rows.append(json.loads(line))

assert len(rows) == 177

counts = Counter()
warnings = []
all_answers = []
task_counts = Counter()
source_counts = Counter()

for row in rows:

    persona = row["persona_id"]

    counts[persona] += 1
    task_counts[row["task"]] += 1
    source_counts[row["source"]] += 1

    messages = row["messages"]

    for message in messages:

        if message["role"] != "assistant":
            continue

        answer = message["content"]

        all_answers.append(answer)

        flags = []

        if not answer.strip():
            flags.append("empty_answer")

        if re.search(
            r"[\u3040-\u30ff\u3400-\u9fff]",
            answer
        ):
            flags.append("foreign_script")

        if re.search(
            r"윤서진|박민호|최하린|AI-USB-17|YS-04",
            answer
        ):
            flags.append("actual_case_reference")

        sentences = [
            item.strip()
            for item in re.split(
                r"[.!?。！？]+", answer
            )
            if item.strip()
        ]

        if persona == "analytical":

            if any(
                sentence.endswith("요")
                for sentence in sentences
            ):
                flags.append("analytical_style")

        elif persona == "observant":

            if any(
                re.search(
                    r"(습니다|입니다|습니까|십시오)$",
                    sentence
                )
                for sentence in sentences
            ):
                flags.append("observant_style")

        elif persona == "practical":

            if len(answer) > 120:
                flags.append("practical_too_long")

        if flags:

            warnings.append({
                "example_id": row["example_id"],
                "persona_id": persona,
                "flags": flags,
                "answer": answer,
            })

duplicates = {
    answer: count
    for answer, count in Counter(
        all_answers
    ).items()
    if count > 1
}

evaluation_path = (
    ROOT.parent / "evaluation"
    / "frozen_persona_eval_v1.jsonl"
)

evaluation = [
    json.loads(line)
    for line in evaluation_path.read_text(
        encoding="utf-8"
    ).splitlines()
    if line.strip()
]

evaluation_questions = {
    row["question"] for row in evaluation
}

training_questions = {
    message["content"]
    for row in rows
    for message in row["messages"]
    if message["role"] == "user"
}

overlap = (
    evaluation_questions
    & training_questions
)

assert not overlap

# Known semantic issues found during manual reading
semantic_review = {
    "SC08-practical": {
        "issue": "Unknown private relationship is asserted as negative.",
        "action": "revise",
    },
    "SC08-observant": {
        "issue": "Unknown private familiarity is asserted as a fact.",
        "action": "revise",
    },
    "MT03-observant": {
        "issue": "Absence of identity or visual records is overstated.",
        "action": "revise",
    },
    "CB008-observant": {
        "issue": "Unknown activity does not necessarily mean it was not witnessed.",
        "action": "review",
    },
    "CB010-observant": {
        "issue": "Unknown liquid type is restated as a lack of direct verification.",
        "action": "review",
    },
}

for row in rows:

    row["training_eligible"] = False

    row["review_status"] = (
        "semantic_review_required"
    )

    if row["example_id"] in semantic_review:

        row["semantic_review_note"] = (
            semantic_review[row["example_id"]]
        )

output = ROOT / "combined_candidates_v2.jsonl"

with output.open("x", encoding="utf-8") as stream:

    for row in rows:

        stream.write(
            json.dumps(
                row,
                ensure_ascii=False
            ) + "\n"
        )

report = {
    "candidate_examples": len(rows),
    "assistant_turns": len(all_answers),
    "persona_distribution": dict(counts),
    "source_distribution": dict(source_counts),
    "task_distribution": dict(task_counts),
    "duplicate_answers": duplicates,
    "automatic_warnings": warnings,
    "known_semantic_review_items": semantic_review,
    "evaluation_exact_question_overlap": len(overlap),
    "training_eligible_examples": 0,
    "semantic_review_completed": False,
    "dataset_sha256": hashlib.sha256(
        output.read_bytes()
    ).hexdigest(),
}

review_path = (
    ROOT.parent / "reviews"
    / "combined_review_v2.json"
)

with review_path.open("x", encoding="utf-8") as stream:

    json.dump(
        report,
        stream,
        ensure_ascii=False,
        indent=2,
    )

print("=== STEP 221-9-D-4-E ===")
print("Combined candidates:", len(rows))
print("Assistant turns:", len(all_answers))
print("Persona distribution:", dict(counts))
print("Unique answers:", len(set(all_answers)))
print("Duplicate answer groups:", len(duplicates))
print("Automatic warning count:", len(warnings))
print("Known semantic review items:", len(semantic_review))
print("Evaluation exact question overlap:", len(overlap))

print("\n=== AUTOMATIC WARNINGS ===")
print(json.dumps(
    warnings,
    ensure_ascii=False,
    indent=2
))

print("\n=== SEMANTIC REVIEW ITEMS ===")
print(json.dumps(
    semantic_review,
    ensure_ascii=False,
    indent=2
))

print("\nDataset SHA256:", report["dataset_sha256"])
print("Saved dataset:", output)
print("Saved review:", review_path)
print("Training eligible examples: 0")
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-4-E COMPLETE ===")
