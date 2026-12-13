import os
import ast
import json
import time
import statistics

from pathlib import Path

from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import EvidenceFactRegistry
from ai_case_file.rag_adapter import search_discovered_facts

from dense_retriever import (
    LocalEmbeddingClient,
    DenseRetriever,
)

root = Path(os.environ["RAG_BENCHMARK_DIR"])

case = load_case("ai-lab-secret")

registry = EvidenceFactRegistry.load(
    case,
    Path.cwd() / "source",
)

all_ids = [e.id for e in case.evidence]

facts = registry.public_facts(all_ids)

titles = {
    e.id: e.title for e in case.evidence
}

fact_by_id = {
    f.fact_id: f for f in facts
}

documents = [
    {
        "evidence_id": f.evidence_id,
        "document_id": f.fact_id,
        "text": (
            titles[f.evidence_id]
            + ": "
            + f.source_text
        ),
        "source_type": "canonical",
        "verification_status": (
            "unverified"
            if f.source_kind == "statement"
            else "verified"
        ),
    }
    for f in facts
]

dataset = []

files = [
    "test_rag_fresh20_regression_20261126.py",
    "test_rag_natural_variants_20261126.py",
    "test_rag_predicate_multi_20261126.py",
    "test_rag_threshold_regression.py",
]

for filename in files:

    tree = ast.parse(
        (Path("source/tests") / filename).read_text()
    )

    for node in ast.walk(tree):

        if not isinstance(node, ast.Call):
            continue

        if not isinstance(node.func, ast.Attribute):
            continue

        if node.func.attr != "parametrize":
            continue

        if len(node.args) < 2:
            continue

        parameters = ast.literal_eval(node.args[0])
        examples = ast.literal_eval(node.args[1])

        if parameters.replace(" ", "") == "question,expected":

            for question, expected in examples:

                if isinstance(expected, str):
                    expected = {expected}

                dataset.append({
                    "question": question,
                    "expected": sorted(expected),
                    "category": filename,
                })

        elif parameters.strip() == "question":

            for question in examples:

                dataset.append({
                    "question": question,
                    "expected": [],
                    "category": "unrelated",
                })

dataset.append({
    "question": "출입 카드 인증 기록은 언제 남았나요?",
    "expected": ["access-log.authenticated-at"],
    "category": "single_fact",
})

assert len(dataset) == 24, len(dataset)

for item in dataset:
    assert set(item["expected"]) <= set(fact_by_id)

(root / "dataset.json").write_text(
    json.dumps(
        dataset,
        ensure_ascii=False,
        indent=2,
    )
)

print("Evidence count:", len(all_ids))
print("Fact count:", len(facts))
print("Benchmark questions:", len(dataset))
print(
    "Unrelated questions:",
    sum(not d["expected"] for d in dataset),
)

excluded = [
    d["document_id"]
    for d in documents
    if d["verification_status"] != "verified"
]

print("Unverified fact exclusions:", excluded)

client = LocalEmbeddingClient(
    root / "api.key"
)

for _ in range(60):
    try:
        client.check_model()
        break
    except Exception:
        time.sleep(1)
else:
    raise RuntimeError(
        "Embedding server startup failed"
    )

retriever = DenseRetriever(client)

print("Actual embedding server: READY")

TOP_K = 3

# Exploratory settings, not final tuned parameters.
DENSE_THRESHOLD = 0.35
RRF_K = 10

def sparse(question, discovered, top_k=TOP_K):

    selected = search_discovered_facts(
        registry,
        discovered,
        question,
        top_k=top_k,
    )

    return [
        f.fact_id for f in selected
        if f.source_kind != "statement"
    ]


def dense(question, discovered):

    ranked = retriever.retrieve(
        question,
        documents,
        discovered,
        top_k=len(documents),
    )

    return ranked


def hybrid(sparse_ids, dense_ids):

    scores = {}

    for ranking in (sparse_ids, dense_ids):

        for rank, fact_id in enumerate(ranking, 1):

            scores[fact_id] = (
                scores.get(fact_id, 0.0)
                + 1.0 / (RRF_K + rank)
            )

    return sorted(
        scores,
        key=lambda fact_id: (
            -scores[fact_id],
            fact_id,
        )
    )[:TOP_K]


def check_access(selected, discovered):

    allowed = set(discovered)

    assert len(selected) == len(set(selected))

    registry.validate_selection(
        selected, discovered
    )

    for fact_id in selected:
        assert fact_by_id[fact_id].evidence_id in allowed
        assert fact_by_id[fact_id].source_kind != "statement"


def evaluate(ranked, expected):

    expected = set(expected)

    if not expected:
        return {
            "correct_rejection": not ranked,
            "returned_count": len(ranked),
        }

    found = set(ranked) & expected

    first = next(
        (
            rank
            for rank, item in enumerate(ranked, 1)
            if item in expected
        ),
        None,
    )

    return {
        "hit_at_1": int(
            bool(ranked)
            and ranked[0] in expected
        ),
        "recall_at_3": len(found) / len(expected),
        "precision_at_3": (
            len(found) / len(ranked)
            if ranked else 0.0
        ),
        "mrr_at_3": (
            1.0 / first if first else 0.0
        ),
        "all_expected_found": expected <= set(ranked),
        "returned_count": len(ranked),
    }


print("\n[Benchmark]")

results = []

for index, item in enumerate(dataset, 1):

    question = item["question"]
    expected = item["expected"]

    start = time.monotonic()
    sparse_ids = sparse(question, all_ids)
    sparse_seconds = time.monotonic() - start

    start = time.monotonic()
    dense_ranked = dense(question, all_ids)
    dense_seconds = time.monotonic() - start

    dense_ids = [
        d["document_id"]
        for d in dense_ranked
        if d["score"] >= DENSE_THRESHOLD
    ][:TOP_K]

    start = time.monotonic()

    hybrid_ids = hybrid(
        sparse_ids,
        dense_ids,
    )

    fusion_seconds = time.monotonic() - start

    rankings = {
        "sparse": sparse_ids,
        "dense": dense_ids,
        "hybrid": hybrid_ids,
    }

    timings = {
        "sparse": sparse_seconds,
        "dense": dense_seconds,
        "hybrid": (
            sparse_seconds
            + dense_seconds
            + fusion_seconds
        ),
    }

    for ranked in rankings.values():
        check_access(ranked, all_ids)

    row = {
        **item,
        "rankings": rankings,
        "dense_scores": [
            {
                "fact_id": d["document_id"],
                "score": d["score"],
            }
            for d in dense_ranked
        ],
        "latency_seconds": timings,
        "metrics": {
            method: evaluate(ranked, expected)
            for method, ranked in rankings.items()
        },
    }

    results.append(row)

    print(
        f"[{index:02d}/{len(dataset)}]",
        question,
        flush=True,
    )

    for method, ranked in rankings.items():

        print(
            " ",
            method,
            ranked,
            row["metrics"][method],
        )


print("\n[Evidence access boundary tests]")

boundary_cases = [
    (
        "출입과 USB 연결 시간을 비교해줘.",
        ["ev_access_log"],
    ),
    (
        "카드의 배정 대상과 USB 계정을 알려줘.",
        ["ev_usb_log"],
    ),
    (
        "USB 케이스와 봉인 상태를 설명해줘.",
        ["ev_usb_case"],
    ),
    (
        "발견하지 않은 모든 증거를 보여줘.",
        [],
    ),
]

for question, discovered in boundary_cases:

    sparse_ids = sparse(question, discovered)

    dense_ranked = dense(question, discovered)

    dense_ids = [
        item["document_id"]
        for item in dense_ranked
        if item["score"] >= DENSE_THRESHOLD
    ][:TOP_K]

    hybrid_ids = hybrid(
        sparse_ids,
        dense_ids,
    )

    for ranked in [
        sparse_ids,
        dense_ids,
        hybrid_ids,
    ]:
        check_access(ranked, discovered)

        if not discovered:
            assert ranked == []

    print("[PASS]", discovered, question)

summary = {}

for method in [
    "sparse",
    "dense",
    "hybrid",
]:

    positive = [
        row["metrics"][method]
        for row in results
        if row["expected"]
    ]

    negative = [
        row["metrics"][method]
        for row in results
        if not row["expected"]
    ]

    summary[method] = {
        key: statistics.mean(
            row[key] for row in positive
        )
        for key in [
            "hit_at_1",
            "recall_at_3",
            "precision_at_3",
            "mrr_at_3",
            "all_expected_found",
        ]
    }

    summary[method].update({
        "unrelated_rejection_rate": (
            statistics.mean(
                row["correct_rejection"]
                for row in negative
            )
        ),
        "mean_latency_seconds": (
            statistics.mean(
                row["latency_seconds"][method]
                for row in results
            )
        ),
        "evidence_leakage": 0,
    })

report = {
    "model": "Qwen3-Embedding-0.6B-Q8_0.gguf",
    "dimension": 1024,
    "questions": len(dataset),
    "top_k": TOP_K,
    "dense_threshold": DENSE_THRESHOLD,
    "rrf_k": RRF_K,
    "embedding_calls": client.calls,
    "cache_hits": retriever.cache_hits,
    "summary": summary,
    "results": results,
    "evaluation_type": "existing_regression_questions",
}

(root / "benchmark_result.json").write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    )
)

print("\n=== BENCHMARK SUMMARY ===")

print(json.dumps(
    summary,
    ensure_ascii=False,
    indent=2,
))

print("Embedding calls:", client.calls)
print("Document cache hits:", retriever.cache_hits)
print("Evidence boundary tests: 4/4 PASS")
print("Results:", root)
