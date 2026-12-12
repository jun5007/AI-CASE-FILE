import json
from pathlib import Path
import unittest

from evaluate_retrieval import evaluate
from retriever import EvidenceRetriever


HERE = Path(__file__).resolve().parent


class RetrievalEvaluationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.questions = json.loads(
            (HERE / "evaluation_questions.json").read_text(encoding="utf-8")
        )
        self.retriever = EvidenceRetriever.from_json(HERE / "sample_public_evidence.json")

    def test_dataset_has_required_fields_and_at_least_twenty_questions(self) -> None:
        self.assertGreaterEqual(len(self.questions), 20)
        required = {
            "query_id",
            "category",
            "question",
            "discovered_evidence_ids",
            "expected_evidence_ids",
            "forbidden_evidence_ids",
        }
        for item in self.questions:
            self.assertTrue(required.issubset(item))
            self.assertTrue(set(item["expected_evidence_ids"]).isdisjoint(item["forbidden_evidence_ids"]))

    def test_improved_quality_and_abstention_regression_thresholds(self) -> None:
        metrics = evaluate(self.retriever, self.questions)["metrics"]
        self.assertGreaterEqual(metrics["recall_at_3"], 0.95)
        self.assertGreaterEqual(metrics["precision_at_3"], 0.35)
        self.assertGreaterEqual(metrics["mrr"], 0.95)
        self.assertEqual(metrics["negative_correct_abstention_rate"], 1.0)
        self.assertEqual(metrics["forbidden_hit_query_count"], 0)


if __name__ == "__main__":
    unittest.main()
