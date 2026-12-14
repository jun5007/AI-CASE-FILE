"""Recompute objective descriptive results from existing experiment records.
No new model calls, data extraction, or human evaluation is performed.
"""
import itertools
import json
import math
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))

def recall(row, method):
    relevant = set(row["expected"])
    return len(relevant.intersection(row["rankings"][method][:3])) / len(relevant)

def sign_flip(values):
    nonzero = [v for v in values if v]
    observed = abs(sum(nonzero))
    extreme = sum(abs(sum(s * v for s, v in zip(signs, nonzero))) >= observed - 1e-10
                  for signs in itertools.product((-1, 1), repeat=len(nonzero)))
    return extreme / (2 ** len(nonzero))

def main():
    v1 = load("research/evidence/v1_before_after.json")["record"]["comparison"]
    print("V1: archived aggregate before/after (not new evaluation)")
    for metric, x in v1.items():
        diff = x["after"] - x["before"]
        if not math.isclose(diff, x["difference"], abs_tol=1e-9):
            raise ValueError("Aggregate difference mismatch: " + metric)
        print(f"{metric}: {x['before']:.6f} -> {x['after']:.6f}; relative change {diff / x['before']:+.2%}")
    persona = load("research/evidence/persona_review.json")["record"]["models"]
    print("\nPersona: all 15 responses per model; undetermined is not correct")
    for model, record in persona.items():
        x = record["all_questions"]
        if x["total"] != x["correct"] + x["incorrect"] + x["undetermined"]:
            raise ValueError("Persona counts mismatch")
        print(f"{model}: {x['correct']}/{x['total']}, "
              f"coverage {(x['correct'] + x['incorrect']) / x['total']:.2%}, "
              f"undetermined {x['undetermined']}")
    rows = load("research/verified_originals/rag/evaluation_result.json")["results"]
    positives = [row for row in rows if row["expected"]]
    negatives = [row for row in rows if not row["expected"]]
    if (len(positives), len(negatives)) != (16, 4):
        raise ValueError("Unexpected RAG sample size")
    print("\nRAG paired per-query comparison (exploratory, development question set)")
    for other in ("sparse", "dense", "hybrid"):
        d = [recall(row, "adaptive") - recall(row, other) for row in positives]
        print(f"Adaptive vs {other}: mean delta {mean(d)*100:+.3f} pp; "
              f"better/tie/worse {sum(v>0 for v in d)}/{sum(v==0 for v in d)}/{sum(v<0 for v in d)}; "
              f"two-sided sign-flip p={sign_flip(d):.3f}")
    for method in ("sparse", "dense", "hybrid", "adaptive"):
        rejected = sum(not row["rankings"][method] for row in negatives)
        print(f"{method} unrelated rejection: {rejected}/{len(negatives)}")
    print("ARCHIVED_EVALUATION: PASS")
    print("No independent semantic evaluation, causal proof, or fresh inference is claimed.")

if __name__ == "__main__":
    main()
