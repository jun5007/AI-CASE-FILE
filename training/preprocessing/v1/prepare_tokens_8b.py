import os
import json
import hashlib
import statistics
import importlib.util

from pathlib import Path
from transformers import AutoTokenizer

root = Path(os.environ["SFT_DIR"])
reviewed = root / "reviewed_v1"

output = root / "tokenized_8b_v1"

if output.exists():
    raise RuntimeError(
        "Tokenized directory already exists"
    )

output.mkdir(mode=0o700)

model = Path(
    "private/models/"
    "Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"
)

tokenizer = AutoTokenizer.from_pretrained(
    str(model),
    local_files_only=True,
    trust_remote_code=False,
)

spec = importlib.util.find_spec("trl")

assert spec is not None
assert spec.submodule_search_locations

template_path = (
    Path(spec.submodule_search_locations[0])
    / "chat_templates"
    / "qwen3_training.jinja"
)

assert template_path.is_file()

template = template_path.read_text()

print("Qwen3 training template: FOUND")

print(
    "Template SHA256:",
    hashlib.sha256(
        template_path.read_bytes()
    ).hexdigest(),
)

def flatten(value):

    if hasattr(value, "tolist"):
        value = value.tolist()

    if isinstance(value, tuple):
        value = list(value)

    if value and isinstance(value[0], list):
        assert len(value) == 1
        value = value[0]

    assert isinstance(value, list)

    assert all(
        type(item) is int
        for item in value
    )

    return value

manifest = json.loads(
    (reviewed / "manifest.json").read_text()
)

report = {
    "model": model.name,
    "max_sequence_length": 512,
    "loss_policy": "assistant_only",
    "train_all_assistant_turns": True,
    "training_approved": False,
    "gpu_training_authorized": False,
    "splits": {},
}

all_ids = set()

for split in ["train", "dev", "test"]:

    path = reviewed / f"{split}.jsonl"

    assert hashlib.sha256(
        path.read_bytes()
    ).hexdigest() == (
        manifest["splits"][split]["sha256"]
    )

    records = [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

    prepared = []
    full_lengths = []
    target_lengths = []

    for row in records:

        messages = row["messages"]

        assert messages[0]["role"] == "system"
        assert messages[-1]["role"] == "assistant"

        assert row["example_id"] not in all_ids

        all_ids.add(row["example_id"])

        result = tokenizer.apply_chat_template(
            messages,
            chat_template=template,
            tokenize=True,
            add_generation_prompt=False,
            enable_thinking=False,
            return_dict=True,
            return_assistant_tokens_mask=True,
        )

        token_ids = flatten(
            result["input_ids"]
        )

        mask = flatten(
            result["assistant_masks"]
        )

        assert len(token_ids) == len(mask)

        assert 0 < len(token_ids) <= 512

        assert all(
            item in (0, 1)
            for item in mask
        )

        assert 0 < sum(mask) < len(token_ids)

        # Validate system/user prompt boundaries
        # for each assistant turn.

        for index, message in enumerate(messages):

            if message["role"] != "assistant":
                continue

            prefix_result = tokenizer.apply_chat_template(
                messages[:index],
                chat_template=template,
                tokenize=True,
                add_generation_prompt=True,
                enable_thinking=False,
                return_dict=True,
            )

            prefix = flatten(
                prefix_result["input_ids"]
            )

            assert token_ids[:len(prefix)] == prefix, (
                row["example_id"],
                "prompt boundary mismatch",
            )

            complete_result = tokenizer.apply_chat_template(
                messages[:index + 1],
                chat_template=template,
                tokenize=True,
                add_generation_prompt=False,
                enable_thinking=False,
                return_dict=True,
            )

            complete = flatten(
                complete_result["input_ids"]
            )

            assert token_ids[:len(complete)] == complete

            selected = [
                token
                for token, marked in zip(
                    token_ids[len(prefix):len(complete)],
                    mask[len(prefix):len(complete)],
                )
                if marked
            ]

            assert selected

            decoded = tokenizer.decode(
                selected,
                skip_special_tokens=False,
                clean_up_tokenization_spaces=False,
            )

            assert decoded.startswith(
                message["content"]
            ), (
                row["example_id"],
                "assistant target mismatch",
            )

            end_id = tokenizer.convert_tokens_to_ids(
                "<|im_end|>"
            )

            assert end_id in selected

        labels = [
            token if marked else -100
            for token, marked in zip(
                token_ids, mask
            )
        ]

        assert any(
            label != -100
            for label in labels
        )

        assert all(
            label == -100 or label == token
            for label, token in zip(
                labels, token_ids
            )
        )

        # Build an independent expected mask from
        # each assistant answer's verified boundaries.

        expected_mask = [0] * len(token_ids)

        for index, message in enumerate(messages):

            if message["role"] != "assistant":
                continue

            start_result = tokenizer.apply_chat_template(
                messages[:index],
                chat_template=template,
                tokenize=True,
                add_generation_prompt=True,
                enable_thinking=False,
                return_dict=True,
            )

            end_result = tokenizer.apply_chat_template(
                messages[:index + 1],
                chat_template=template,
                tokenize=True,
                add_generation_prompt=False,
                enable_thinking=False,
                return_dict=True,
            )

            start = len(flatten(
                start_result["input_ids"]
            ))

            stop = len(flatten(
                end_result["input_ids"]
            ))

            for position in range(start, stop):
                expected_mask[position] = 1

        assert all(
            not marked or allowed
            for marked, allowed in zip(
                mask, expected_mask
            )
        ), "Non-assistant tokens supervised"

        full_lengths.append(len(token_ids))
        target_lengths.append(sum(mask))

        prepared.append({
            "example_id": row["example_id"],
            "input_ids": token_ids,
            "attention_mask": [1] * len(token_ids),
            "labels": labels,
        })

    out = output / f"{split}.jsonl"

    with out.open("w", encoding="utf-8") as file:

        for row in prepared:
            file.write(
                json.dumps(row) + "\n"
            )

    summary = {
        "rows": len(prepared),
        "mean_sequence_tokens": round(
            statistics.mean(full_lengths), 2
        ),
        "maximum_sequence_tokens": max(full_lengths),
        "mean_supervised_tokens": round(
            statistics.mean(target_lengths), 2
        ),
        "total_supervised_tokens": sum(target_lengths),
        "supervised_token_ratio": round(
            sum(target_lengths) / sum(full_lengths), 6
        ),
        "invalid_masks": 0,
        "sha256": hashlib.sha256(
            out.read_bytes()
        ).hexdigest(),
    }

    report["splits"][split] = summary

    print("\nSplit:", split)
    print(json.dumps(summary, indent=2))

(output / "manifest.json").write_text(
    json.dumps(report, indent=2)
)

print("\nAssistant-only loss mask: PASS")
print("System and user supervision excluded: PASS")
print("Assistant end token supervision: PASS")
print("Total validated examples:", len(all_ids))
print("Tokenized dataset:", output)
