"""Measure deterministic retrieval quality without network or model calls."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from typing import Iterable

from retriever import EvidenceRetriever


HERE = Path(__file__).resolve().parent


def _unique_evidence_ids(results: Iterable[object], limit: int = 3) -> list[str]:
    ids: list[str] = []
    for result in results:
        evidence_id = str(result.evidence_id)
        if evidence_id not in ids:
            ids.append(evidence_id)
        if len(ids) == limit:
            break
    return ids


def evaluate(
    retriever: EvidenceRetriever,
    questions: list[dict[str, object]],
) -> dict[str, object]:
    positive_rows: list[dict[str, object]] = []
    negative_rows: list[dict[str, object]] = []
    category_totals: dict[str, list[float]] = defaultdict(list)

    for item in questions:
        expected = [str(value) for value in item["expected_evidence_ids"]]
        forbidden = {str(value) for value in item["forbidden_evidence_ids"]}
        results = retriever.retrieve(
            str(item["question"]),
            item["discovered_evidence_ids"],
            top_k=3,
        )
        retrieved = _unique_evidence_ids(results, 3)
        forbidden_hits = [value for value in retrieved if value in forbidden]

        row = {
            "query_id": item["query_id"],
            "category": item["category"],
            "question": item["question"],
            "expected": expected,
            "retrieved_at_3": retrieved,
            "forbidden_hits": forbidden_hits,
        }
        if expected:
            relevant_hits = len(set(retrieved) & set(expected))
            recall = relevant_hits / len(set(expected))
            precision = relevant_hits / 3
            reciprocal_rank = 0.0
            for rank, evidence_id in enumerate(retrieved, start=1):
                if evidence_id in expected:
                    reciprocal_rank = 1 / rank
                    break
            row.update(
                {
                    "recall_at_3": recall,
                    "precision_at_3": precision,
                    "reciprocal_rank": reciprocal_rank,
                }
            )
            positive_rows.append(row)
            category_totals[str(item["category"])].append(recall)
        else:
            row["correct_abstention"] = not retrieved
            negative_rows.append(row)

    positive_count = len(positive_rows)
    metrics = {
        "positive_query_count": positive_count,
        "negative_query_count": len(negative_rows),
        "recall_at_3": sum(float(row["recall_at_3"]) for row in positive_rows) / positive_count,
        "precision_at_3": sum(float(row["precision_at_3"]) for row in positive_rows) / positive_count,
        "mrr": sum(float(row["reciprocal_rank"]) for row in positive_rows) / positive_count,
        "negative_correct_abstention_rate": (
            sum(bool(row["correct_abstention"]) for row in negative_rows) / len(negative_rows)
            if negative_rows
            else 1.0
        ),
        "forbidden_hit_query_count": sum(bool(row["forbidden_hits"]) for row in positive_rows + negative_rows),
    }
    return {
        "metric_definition": {
            "scope": "Recall@3, Precision@3, MRR are macro averages over queries with at least one expected evidence ID.",
            "precision_denominator": 3,
            "negative_queries": "Queries with no expected evidence are reported separately as correct abstention rate.",
        },
        "metrics": metrics,
        "category_recall_at_3": {
            category: sum(values) / len(values)
            for category, values in sorted(category_totals.items())
        },
        "positive_queries": positive_rows,
        "negative_queries": negative_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, default=HERE / "sample_public_evidence.json")
    parser.add_argument("--questions", type=Path, default=HERE / "evaluation_questions.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    report = evaluate(EvidenceRetriever.from_json(args.evidence), questions)
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
