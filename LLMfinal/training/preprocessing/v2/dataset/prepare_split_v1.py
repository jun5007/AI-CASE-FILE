import json
import random
import hashlib

from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent.parent

source = ROOT / "dataset/prompt_aligned_candidates_v1.jsonl"
evaluation = ROOT / "evaluation/frozen_persona_eval_v1.jsonl"

expected = {
    source:
        "c2d8e309ec79dfc41aecced75b4dd6e18e2449a4f2fc6bba1ac0207be18621fb",
    evaluation:
        "c43ac5dc146beb6846a574fa1b4de669035068f68abaca6625b601b52b85cba5",
}

def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

def load_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]

for path, digest in expected.items():
    assert sha256(path) == digest

rows = load_jsonl(source)
test = load_jsonl(evaluation)

assert len(rows) == 177
assert len(test) == 45

PERSONAS = {
    "analytical",
    "practical",
    "observant",
}

groups = defaultdict(list)

for row in rows:

    groups[row["scenario_id"]].append(row)

    messages = row["messages"]

    assert messages[0]["role"] == "system"

    assert messages[-1]["role"] == "assistant"

    payload = json.loads(
        messages[0]["content"]
    )

    assert payload["identity"]["persona_id"] == row["persona_id"]

    assert {
        "identity",
        "private_role_state",
        "discovered_public_evidence",
        "retrieved_canonical_facts",
        "unverified_visual_context",
        "persona_style_profile",
        "allowed_actions",
        "rules",
    }.issubset(payload)

    for index, message in enumerate(
        messages[1:]
    ):

        expected_role = (
            "user" if index % 2 == 0
            else "assistant"
        )

        assert message["role"] == expected_role

        assert message["content"].strip()

    assert row["training_eligible"] is False

assert len(groups) == 59

for sid, group in groups.items():

    assert len(group) == 3

    assert {
        row["persona_id"]
        for row in group
    } == PERSONAS

# Divide scenarios according to context type.
categories = defaultdict(list)

for sid, group in groups.items():

    row = group[0]

    payload = json.loads(
        row["messages"][0]["content"]
    )

    if len(row["messages"]) > 3:
        category = "multiturn"

    elif payload["unverified_visual_context"]:
        category = "visual"

    elif payload["retrieved_canonical_facts"]:
        category = "public_fact"

    elif row["original_context"]:
        category = "scenario"

    else:
        category = "general"

    categories[category].append(sid)

rng = random.Random(42)

dev_ids = set()

# Preserve different task structures in Dev.
for category, ids in sorted(categories.items()):

    ids = sorted(ids)
    rng.shuffle(ids)

    if len(ids) >= 2:
        dev_ids.add(ids[0])

remaining = sorted(
    set(groups) - dev_ids
)

rng.shuffle(remaining)

for sid in remaining:

    if len(dev_ids) >= 9:
        break

    dev_ids.add(sid)

train_ids = set(groups) - dev_ids

assert len(train_ids) == 50
assert len(dev_ids) == 9
assert not train_ids & dev_ids

train = [
    row for row in rows
    if row["scenario_id"] in train_ids
]

dev = [
    row for row in rows
    if row["scenario_id"] in dev_ids
]

assert len(train) == 150
assert len(dev) == 27

def questions(dataset):

    return {
        msg["content"]
        for row in dataset
        for msg in row["messages"]
        if msg["role"] == "user"
    }

train_questions = questions(train)
dev_questions = questions(dev)

test_questions = {
    row["question"] for row in test
}

test_questions.update(
    msg["content"]
    for row in test
    for msg in row.get("history", [])
    if msg["role"] == "user"
)

assert not train_questions & dev_questions
assert not train_questions & test_questions
assert not dev_questions & test_questions

def stats(dataset):

    result = Counter()

    for row in dataset:

        result["examples"] += 1
        result[row["persona_id"]] += 1

        payload = json.loads(
            row["messages"][0]["content"]
        )

        if len(row["messages"]) > 3:
            result["multiturn"] += 1

        if payload["retrieved_canonical_facts"]:
            result["public_fact"] += 1

        if payload["unverified_visual_context"]:
            result["visual"] += 1

        result["assistant_turns"] += sum(
            msg["role"] == "assistant"
            for msg in row["messages"]
        )

    return dict(result)

destination = ROOT / "split_candidates_v1"

destination.mkdir(
    mode=0o700,
    exist_ok=False
)

for name, dataset in (
    ("train", train),
    ("dev", dev),
):

    path = destination / (name + ".jsonl")

    with path.open("x", encoding="utf-8") as stream:

        for row in dataset:

            stream.write(
                json.dumps(
                    row,
                    ensure_ascii=False
                ) + "\n"
            )

manifest = {
    "seed": 42,
    "source_sha256": sha256(source),
    "evaluation_sha256": sha256(evaluation),
    "train": stats(train),
    "dev": stats(dev),
    "test_examples": len(test),
    "train_scenario_ids": sorted(train_ids),
    "dev_scenario_ids": sorted(dev_ids),
    "scenario_overlap": 0,
    "exact_question_overlap": 0,
    "train_sha256": sha256(
        destination / "train.jsonl"
    ),
    "dev_sha256": sha256(
        destination / "dev.jsonl"
    ),
    "semantic_review_completed": False,
    "training_authorized": False,
}

with (
    destination / "split_manifest.json"
).open("x", encoding="utf-8") as stream:

    json.dump(
        manifest,
        stream,
        ensure_ascii=False,
        indent=2
    )

print("=== STEP 221-9-D-4-I ===")

print("Train:", json.dumps(
    manifest["train"], ensure_ascii=False
))

print("Dev:", json.dumps(
    manifest["dev"], ensure_ascii=False
))

print("Independent test examples:", len(test))
print("Train scenarios:", len(train_ids))
print("Dev scenarios:", len(dev_ids))
print("Scenario overlap: 0")
print("Exact question overlap: 0")
print("Train SHA256:", manifest["train_sha256"])
print("Dev SHA256:", manifest["dev_sha256"])
print("Saved directory:", destination)
print("Data structure validation: PASS")
print("Full semantic review completed: NO")
print("Training authorized: NO")
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-4-I COMPLETE ===")
