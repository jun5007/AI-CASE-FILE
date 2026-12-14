"""Create a NEW deterministic V3-style dataset from authorized AI Hub ZIP.
This does not recreate historical sample IDs, selection or exact trained weights.
Outputs must stay outside the repository and must not be redistributed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
from verified_originals.rebuild_v3_preprocessing import rebuild_full, write_jsonl
from verified_originals.rebuild_v3_tokenization import tokenize_record

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/base_metadata/Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"

def key(seed, *parts):
    return hashlib.sha256("|".join(map(str, (seed, *parts))).encode("utf-8")).hexdigest()

def select(rows, count, seed, excluded, topics):
    candidates = []
    for row in rows:
        if row["rating"] < 4.8 or row["group_id"] in excluded:
            continue
        if topics and row["topic"] not in topics:
            continue
        messages = row["messages"]
        for start in range(1, len(messages), 2):
            for size in (2, 4):
                window = messages[start:start+size]
                if len(window) != size or [x["role"] for x in window] != ["user", "assistant"] * (size // 2):
                    continue
                if any(not x["content"].strip() for x in window):
                    continue
                order = key(seed, row["group_id"], row["target_persona"], start, size)
                candidates.append((order, row, start, size))
    result = []
    seen = set(excluded)
    for _, row, start, size in sorted(candidates, key=lambda item: item[0]):
        group = row["group_id"]
        if group in seen:
            continue
        item = dict(row)
        item["messages"] = row["messages"][:1] + row["messages"][start:start+size]
        result.append(item)
        seen.add(group)
        if len(result) == count:
            return result
    raise ValueError(f"Only {len(result)} qualifying groups; required {count}")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw-zip", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--topics", nargs="+", help="Optional exact topic names; default all topics")
    a = p.parse_args()
    out = a.output_dir.resolve()
    if out.exists() or out.is_relative_to(ROOT.parent):
        p.error("Choose a NEW output directory outside the repository.")
    out.mkdir(parents=True)
    raw = out / "raw"
    raw.mkdir()
    with zipfile.ZipFile(a.raw_zip) as z:
        for name in z.namelist():
            if not (raw / name).resolve().is_relative_to(raw):
                raise ValueError("Unsafe archive member")
        z.extractall(raw)
    roots = [r for r in [raw, *raw.rglob("*")] if r.is_dir()
             and (r / "Training").is_dir() and (r / "Validation").is_dir()]
    if len(roots) != 1:
        raise ValueError("Expected one Training/Validation root")
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL), local_files_only=True)
    processed = out / "processed"
    tokenized = out / "tokenized"
    processed.mkdir()
    tokenized.mkdir()
    groups = set()
    stats = {}
    for split, source, count in [("train", "Training", 1000), ("dev", "Validation", 200)]:
        rows = rebuild_full(roots[0], source)
        sample = select(rows, count, a.seed, groups, set(a.topics or []))
        groups.update(r["group_id"] for r in sample)
        write_jsonl(processed / f"fast_{split}.jsonl", sample)
        dest = tokenized / f"{split}.jsonl"
        with dest.open("w", encoding="utf-8", newline="\n") as f:
            for i, row in enumerate(sample):
                record = tokenize_record(row, tokenizer, f"new_{split}_{i:04d}")
                if not any(label != -100 for label in record["labels"]):
                    raise ValueError("No supervised token in selected example")
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        stats[split] = {"records": count, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()}
    meta = {"dataset_kind": "new_deterministic_v3_style_not_historical", "seed": a.seed,
            "topics": a.topics, "raw_zip_sha256": hashlib.sha256(a.raw_zip.read_bytes()).hexdigest(),
            "files": stats, "max_sequence_length": 384, "train_dev_group_overlap": 0}
    (tokenized / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("NEW_DATA_PREPARATION: PASS (not historical V3 exact reproduction)")

if __name__ == "__main__":
    main()
