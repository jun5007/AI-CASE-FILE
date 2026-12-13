"""Reconstructed V3 tokenization pipeline, 2026-12-13."""

import argparse
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tokenize_record(row, tokenizer, example_id):

    result = tokenizer.apply_chat_template(
        row["messages"],
        tokenize=True,
        add_generation_prompt=False,
        enable_thinking=False,
    )

    if hasattr(result, "keys"):
        result = result["input_ids"]

    ids = list(result)[:384]

    header = tokenizer.encode(
        "<|im_start|>assistant\n",
        add_special_tokens=False,
    )

    end_id = tokenizer.convert_tokens_to_ids("<|im_end|>")

    labels = [-100] * len(ids)
    h = len(header)

    for j in range(len(ids) - h + 1):

        if ids[j:j+h] != header:
            continue

        begin = j + h
        end = begin

        while end < len(ids) and ids[end] != end_id:
            end += 1

        if end < len(ids):
            end += 1

        labels[begin:end] = ids[begin:end]

    return {
        "example_id": example_id,
        "group_id": row["group_id"],
        "input_ids": ids,
        "attention_mask": [1] * len(ids),
        "labels": labels,
    }


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--id-map", type=Path)
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(
        args.model_dir,
        local_files_only=True,
    )

    mapping = {}

    if args.id_map:
        mapping = json.loads(
            args.id_map.read_text(encoding="utf-8")
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)

    for split in ["train", "dev"]:

        rows = read_jsonl(
            args.input_dir / f"fast_{split}.jsonl"
        )

        output = args.output_dir / f"{split}.jsonl"

        with output.open(
            "w", encoding="utf-8", newline="\n"
        ) as f:

            for i, row in enumerate(rows):

                group = row["group_id"]

                if args.id_map:
                    example_id = mapping[split][group]
                else:
                    example_id = f"{group}_{i}"

                record = tokenize_record(
                    row, tokenizer, example_id
                )

                f.write(
                    json.dumps(record, ensure_ascii=False)
                    + "\n"
                )

        print(split, "records:", len(rows))
        print("SHA256:", sha256(output))


if __name__ == "__main__":
    main()
