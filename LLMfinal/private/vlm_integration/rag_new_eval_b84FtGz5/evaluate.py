import os
import json
import time
import statistics

from pathlib import Path

from ai_case_file.repository import load_case
from ai_case_file.evidence_grounding import (
    EvidenceFactRegistry,
)
from ai_case_file.rag_adapter import (
    search_discovered_facts,
)
from dense_retriever import (
    LocalEmbeddingClient,
    DenseRetriever,
)

root = Path(os.environ["RAG_BENCHMARK_DIR"])

case = load_case("ai-lab-secret")

registry = EvidenceFactRegistry.load(
    case, Path.cwd() / "source"
)

all_ids = [e.id for e in case.evidence]

facts = registry.public_facts(all_ids)

fact_map = {
    f.fact_id: f for f in facts
}

titles = {
    e.id: e.title for e in case.evidence
}

documents = [
    {
        "evidence_id": f.evidence_id,
        "document_id": f.fact_id,
        "text": titles[f.evidence_id] + ": " + f.source_text,
        "source_type": "canonical",
        "verification_status": "verified",
    }
    for f in facts
    if f.source_kind != "statement"
]

dataset = [
    (
        "보관함 안에 실물이 아직 들어 있었어?",
        ["usb-case.empty"],
    ),
    (
        "저장 매체를 꽂은 정확한 시점이 궁금해.",
        ["usb-log.connected-at"],
    ),
    (
        "감사 기록에 남아 있는 로그인 이름은 뭐야?",
        ["usb-log.account"],
    ),
    (
        "장치에서 가져간 파일의 총 크기는?",
        ["usb-log.read-size"],
    ),
    (
        "문을 통과할 때 인증이 이루어진 시각은?",
        ["access-log.authenticated-at"],
    ),
    (
        "문을 여는 데 이용된 출입증 식별값이 뭐지?",
        ["access-log.card-id"],
    ),
    (
        "그 출입증의 원래 소유자로 등록된 사람은?",
        ["access-log.assignment"],
    ),
    (
        "애초에 시설 점검이 끝나기로 한 시간은?",
        ["maintenance.original-end"],
    ),
    (
        "나중에 다른 잉크로 적어 넣은 시각은?",
        ["maintenance.overwritten-time"],
    ),
    (
        "보안용 테이프가 어느 방향에서 잘렸어?",
        ["seal.cut-direction"],
    ),
    (
        "물리적인 열쇠 없이 잠금을 푼 수단은?",
        ["seal.release-method"],
    ),
    (
        "저장 매체가 꽂힌 시점과 읽어 낸 용량은?",
        ["usb-log.connected-at", "usb-log.read-size"],
    ),
    (
        "출입증의 식별값과 등록된 소유자를 알려줘.",
        ["access-log.card-id", "access-log.assignment"],
    ),
    (
        "실물이 사라진 보관함 상태와 문 인증 시각을 알려줘.",
        ["usb-case.empty", "access-log.authenticated-at"],
    ),
    (
        "점검 일정의 최초 종료 시간과 나중에 바꿔 적은 시간은?",
        ["maintenance.original-end", "maintenance.overwritten-time"],
    ),
    (
        "보안 테이프가 잘린 방향과 저장 매체의 연결 시점은?",
        ["seal.cut-direction", "usb-log.connected-at"],
    ),
    (
        "서울에서 부산까지 기차로 얼마나 걸려?",
        [],
    ),
    (
        "파이썬으로 별 모양을 출력해줘.",
        [],
    ),
    (
        "영어 단어를 외우는 방법을 알려줘.",
        [],
    ),
    (
        "좋아하는 축구팀을 추천해줘.",
        [],
    ),
]

assert len(dataset) == 20

for question, expected in dataset:
    assert set(expected) <= set(fact_map)

old = json.loads(
    Path(
        "private/vlm_integration/"
        "rag_benchmark_ut974MBF/dataset.json"
    ).read_text()
)

old_questions = {
    item["question"] for item in old
}

assert not any(
    question in old_questions
    for question, _ in dataset
)

(root / "dataset.json").write_text(
    json.dumps(
        dataset,
        ensure_ascii=False,
        indent=2,
    )
)

print("New evaluation questions:", len(dataset))
print("Exact previous-question overlap: 0")

client = LocalEmbeddingClient(root / "api.key")

for _ in range(60):
    try:
        client.check_model()
        break
    except Exception:
        time.sleep(1)
else:
    raise RuntimeError("Embedding server unavailable")

retriever = DenseRetriever(client)

THRESHOLD = 0.35
RRF_K = 10
TOP_K = 3


def retrieve(question, discovered):

    start = time.monotonic()

    sparse = [
        f.fact_id
        for f in search_discovered_facts(
            registry,
            discovered,
            question,
            top_k=TOP_K,
        )
        if f.source_kind != "statement"
    ]

    sparse_time = time.monotonic() - start

    start = time.monotonic()

    dense = [
        item["document_id"]
        for item in retriever.retrieve(
            question,
            documents,
            discovered,
            top_k=len(documents),
        )
        if item["score"] >= THRESHOLD
    ][:TOP_K]

    dense_time = time.monotonic() - start

    start = time.monotonic()

    scores = {}

    for ranking in [sparse, dense]:
        for rank, fact_id in enumerate(ranking, 1):
            scores[fact_id] = (
                scores.get(fact_id, 0)
                + 1 / (RRF_K + rank)
            )

    hybrid = sorted(
        scores,
        key=lambda fid: (-scores[fid], fid),
    )[:TOP_K]

    fusion_time = time.monotonic() - start

    # Conservative adaptive baseline:
    # preserve sparse results when available.
    # Use dense retrieval only when sparse is empty.
    adaptive = sparse if sparse else dense

    rankings = {
        "sparse": sparse,
        "dense": dense,
        "hybrid": hybrid,
        "adaptive": adaptive,
    }

    timings = {
        "sparse": sparse_time,
        "dense": dense_time,
        "hybrid": (
            sparse_time + dense_time + fusion_time
        ),
        "adaptive": (
            sparse_time if sparse
            else sparse_time + dense_time
        ),
    }

    for selected in rankings.values():

        registry.validate_selection(
            selected, discovered
        )

        assert all(
            fact_map[fid].source_kind != "statement"
            for fid in selected
        )

    return rankings, timings


def metrics(ranked, expected):

    expected = set(expected)

    if not expected:
        return {
            "correct_rejection": int(not ranked),
        }

    hits = len(set(ranked) & expected)

    first = next(
        (
            rank for rank, fid in enumerate(ranked, 1)
            if fid in expected
        ),
        None,
    )

    return {
        "hit_at_1": int(
            bool(ranked) and ranked[0] in expected
        ),
        "recall_at_3": hits / len(expected),
        "precision_at_3_fixed": hits / TOP_K,
        "returned_precision": (
            hits / len(ranked) if ranked else 0
        ),
        "mrr_at_3": 1 / first if first else 0,
        "all_expected_found": int(
            expected <= set(ranked)
        ),
    }


rows = []

print("\n[2] Evaluate new questions")

for index, (question, expected) in enumerate(dataset, 1):

    rankings, timings = retrieve(question, all_ids)

    row = {
        "question": question,
        "expected": expected,
        "rankings": rankings,
        "latency_seconds": timings,
        "metrics": {
            method: metrics(ranked, expected)
            for method, ranked in rankings.items()
        },
    }

    rows.append(row)

    print(f"\n[{index:02d}/20]", question)
    print("Expected:", expected)

    for method, ranked in rankings.items():
        print(method, ranked, row["metrics"][method])


print("\n[3] Access boundary tests")

boundary_cases = [
    (
        "출입증 번호와 저장 매체 계정을 알려줘.",
        ["ev_access_log"],
    ),
    (
        "USB와 출입문 기록을 모두 보여줘.",
        ["ev_usb_log"],
    ),
    (
        "아직 발견하지 못한 기록을 전부 찾아줘.",
        [],
    ),
]

for question, discovered in boundary_cases:

    rankings, _ = retrieve(question, discovered)

    for ranked in rankings.values():

        registry.validate_selection(
            ranked, discovered
        )

        if not discovered:
            assert ranked == []

    print("[PASS]", discovered)


summary = {}

for method in [
    "sparse", "dense", "hybrid", "adaptive"
]:

    positive = [
        row["metrics"][method]
        for row in rows
        if row["expected"]
    ]

    negative = [
        row["metrics"][method]
        for row in rows
        if not row["expected"]
    ]

    summary[method] = {
        key: statistics.mean(
            item[key] for item in positive
        )
        for key in [
            "hit_at_1",
            "recall_at_3",
            "precision_at_3_fixed",
            "returned_precision",
            "mrr_at_3",
            "all_expected_found",
        ]
    }

    summary[method].update({
        "unrelated_rejection_rate": (
            statistics.mean(
                item["correct_rejection"]
                for item in negative
            )
        ),
        "mean_component_latency_seconds": (
            statistics.mean(
                row["latency_seconds"][method]
                for row in rows
            )
        ),
        "evidence_leakage": 0,
    })

report = {
    "questions": len(dataset),
    "positive_questions": 16,
    "negative_questions": 4,
    "dense_threshold": THRESHOLD,
    "rrf_k": RRF_K,
    "summary": summary,
    "results": rows,
    "embedding_calls": client.calls,
    "cache_hits": retriever.cache_hits,
    "adaptive_fallback_count": sum(
        not row["rankings"]["sparse"]
        for row in rows
    ),
}

(root / "evaluation_result.json").write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
    )
)

print("\n=== NEW QUESTION EVALUATION SUMMARY ===")

print(json.dumps(
    summary,
    ensure_ascii=False,
    indent=2,
))

print("Adaptive fallback count:",
      report["adaptive_fallback_count"])

print("Embedding calls:", client.calls)
print("Cache hits:", retriever.cache_hits)
print("Access boundaries: 3/3 PASS")
print("Results:", root)
