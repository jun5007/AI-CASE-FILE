"""Train a NEW V3-style adapter with the original QLoRA configuration.
Use only locally authorized data. This is not the historical V3 run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tokenized", type=Path, required=True)
    p.add_argument("--training-root", type=Path, required=True)
    p.add_argument("--train", action="store_true", help="Explicitly start GPU training")
    a = p.parse_args()
    root = a.training_root.resolve()
    data = a.tokenized.resolve()
    if root.is_relative_to(REPO) or data.is_relative_to(REPO):
        p.error("Use authorized data and a dedicated training root outside the repository.")
    m = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    if m.get("dataset_kind") != "new_deterministic_v3_style_not_historical":
        p.error("Expected a new dataset from prepare_v3_from_aihub.py")
    datasets = {}
    groups = set()
    for split, count in (("train", 1000), ("dev", 200)):
        raw = (data / (split + ".jsonl")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != m["files"][split]["sha256"]:
            raise ValueError("Dataset hash mismatch: " + split)
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if len(rows) != count:
            raise ValueError("Dataset count mismatch: " + split)
        for row in rows:
            g = row["group_id"]
            if g in groups:
                raise ValueError("Duplicate dialogue group")
            groups.add(g)
            ids, mask, labels = row["input_ids"], row["attention_mask"], row["labels"]
            if not (len(ids) == len(mask) == len(labels) <= 384 and len(ids) > 0
                    and all(x == 1 for x in mask)
                    and all(label in (-100, token) for token, label in zip(ids, labels))
                    and any(label != -100 for label in labels)):
                raise ValueError("Invalid tokenized row")
        datasets[split] = rows
    print("NEW V3 preflight: 1000/200, group separation and file hashes PASS")
    if not a.train:
        print("No GPU training requested.")
        return
    model = root / "private/models/Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"
    if not all((model / f"model-{i:05d}-of-00005.safetensors").is_file() for i in range(1, 6)):
        raise FileNotFoundError("Use download_training_model.py for the pinned training base.")
    run = root / "private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/training_runs/qwen3_8b_persona_v3_fast"
    if run.exists():
        raise FileExistsError("Use a separate training root; do not overwrite a prior run.")
    os.environ["AI_CASE_PROJECT_ROOT"] = str(root)
    import train_v3_fast as original
    original.train(datasets)
    report = run / "training_result.json"
    result = json.loads(report.read_text(encoding="utf-8"))
    result["experiment_version"] = "new_v3_style_retraining_not_historical"
    result["dataset_manifest"] = m
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("NEW_V3_TRAINING_COMPLETE (not the historical model)")

if __name__ == "__main__":
    main()
