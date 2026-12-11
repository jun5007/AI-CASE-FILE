import time

from ai_case_file.rag_adapter import (
    search_discovered_facts,
)

from dense_retriever import DenseRetriever


class AdaptiveRAG:

    def __init__(
        self,
        embedding_client,
        threshold=0.35,
    ):

        if not 0 <= threshold <= 1:
            raise ValueError("Invalid threshold")

        self.dense = DenseRetriever(
            embedding_client
        )

        self.threshold = threshold

    def retrieve(
        self,
        registry,
        discovered_evidence,
        question,
        *,
        top_k=3,
    ):

        start = time.monotonic()

        allowed = list(
            dict.fromkeys(discovered_evidence)
        )

        method = "none"
        fallback_reason = None
        selected = []

        if allowed and question.strip() and top_k > 0:

            selected = [
                fact
                for fact in search_discovered_facts(
                    registry,
                    allowed,
                    question,
                    top_k=top_k,
                )
                if fact.source_kind != "statement"
            ]

            method = "sparse"

            if not selected:

                method = "dense_fallback"

                titles = {
                    evidence.id: evidence.title
                    for evidence in registry.case.evidence
                }

                documents = [
                    {
                        "evidence_id": fact.evidence_id,
                        "document_id": fact.fact_id,
                        "text": (
                            titles[fact.evidence_id]
                            + ": "
                            + fact.source_text
                        ),
                        "source_type": "canonical",
                        "verification_status": "verified",
                    }
                    for fact in registry.public_facts(
                        allowed
                    )
                    if fact.source_kind != "statement"
                ]

                try:

                    ranked = self.dense.retrieve(
                        question,
                        documents,
                        allowed,
                        top_k=top_k,
                    )

                    selected = registry.validate_selection(
                        [
                            item["document_id"]
                            for item in ranked
                            if item["score"] >= self.threshold
                        ],
                        allowed,
                    )

                except Exception:

                    method = "dense_unavailable"

                    fallback_reason = (
                        "Embedding retrieval unavailable"
                    )

                    selected = []

        selected = registry.validate_selection(
            [fact.fact_id for fact in selected],
            allowed,
        )

        if any(
            fact.source_kind == "statement"
            for fact in selected
        ):
            raise ValueError(
                "Unverified fact selection"
            )

        return {
            "facts": selected,
            "method": method,
            "fallback_reason": fallback_reason,
            "latency_seconds": (
                time.monotonic() - start
            ),
            "threshold": self.threshold,
        }
