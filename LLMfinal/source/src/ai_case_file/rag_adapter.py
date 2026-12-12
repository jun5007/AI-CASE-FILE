"""CASE 001 RAG adapter. No model calls or session mutations."""

from __future__ import annotations

from .evidence_grounding import EvidenceFactRegistry
from .rag_retriever import (
    EvidenceFact as IndexFact,
    EvidenceRetriever,
    _relevance,
)


_PREDICATE_ALIASES = {
    "asset_id": ("자산 번호", "자산번호", "케이스 번호"),
    "is_empty": ("비어", "빈 케이스", "케이스 상태", "내용물", "케이스의 상태", "장치가 남아", "장치가 있는지"),
    "connected_at": ("연결 시각", "연결 시간", "연결 로그 시각", "연결된 시점", "연결한 시간", "연결 시점", "연결된 시간"),
    "recorded_account": ("계정", "로그인 아이디"),
    "read_size_gb": ("읽은 용량", "읽기 용량", "읽은 크기", "읽어간 데이터", "데이터 크기", "읽어간", "읽은 데이터 용량", "데이터 용량", "gb"),
    "authenticated_at": ("인증 시각", "인증 시간", "출입 시각", "인증 시점", "카드 사용 시간"),
    "card_id": ("카드 번호", "인증 카드", "출입 카드 id"),
    "assigned_to": ("배정자", "배정된 사람", "카드 배정", "배정"),
    "end_time": ("원본 종료", "원래 종료", "종료 시각"),
    "overwritten_time": (
        "덧쓴", "추가 시각", "수정 시각", "수정된 시간",
        "덧씌워진", "덧씌운", "고쳐쓴", "추가 기록 시각", "추가 기록"
    ),
    "matches_asset": ("봉인 슬롯", "슬롯 번호", "봉인 번호"),
    "cut_direction": ("절단 방향", "절단", "잘린 방향"),
    "release_method_trace": (
        "해제 방식", "해제 방법", "해제",
        "어떤 방식으로 열", "어떻게 열", "무슨 방식으로 열",
    ),
}


def _compact(text: str) -> str:
    return "".join(text.casefold().split())


def _predicate_rerank(
    registry,
    public,
    indexed,
    titles,
    discovered_evidence,
    question,
    top_k,
    baseline,
):
    """Rerank multi-fact questions using question-to-predicate aliases.

    Only canonical facts from already-discovered evidence are eligible.
    Fall back to the original lexical ranking when no predicate is matched.
    """
    markers = (
        "와 ", "과 ", "및 ", "각각", "함께",
        "동시에", "비교", "그리고",
    )
    discovered = set(discovered_evidence)
    focused = registry.relevant_evidence_ids(
        question, discovered_evidence
    )

    # Connectives are not always explicit in natural Korean questions.
    # Two separately recognized evidence sources also indicate a
    # possible multi-fact question.
    explicit_multi = any(marker in question for marker in markers)
    if not explicit_multi and len(focused) < 2:
        return baseline

    if len(focused) >= len(discovered):
        focused = discovered

    original_index = {
        fact.fact_id: fact for fact in indexed
    }

    query = _compact(question)
    ranked = []

    for fact in public:
        if fact.evidence_id not in focused:
            continue

        search_fact = IndexFact(
            evidence_id=fact.evidence_id,
            fact_id=fact.fact_id,
            source_text=fact.source_text,
            evidence_type=original_index[fact.fact_id].evidence_type,
            verification_status=(
                original_index[fact.fact_id].verification_status
            ),
            source_label=titles.get(fact.evidence_id, ""),
            search_terms=(str(fact.subject), str(fact.predicate)),
        )

        lexical = _relevance(question, search_fact)

        matches = sum(
            _compact(alias) in query
            for alias in _PREDICATE_ALIASES.get(
                str(fact.predicate), ()
            )
        )

        score = lexical + min(matches, 2) * 0.8

        ranked.append((
            score,
            fact.evidence_id,
            fact.fact_id,
            matches,
        ))

    if not any(item[3] for item in ranked):
        return baseline

    ranked.sort(key=lambda item: (-item[0], item[1], item[2]))

    selected_ids = []

    # Multiple explicitly relevant evidence sources:
    # reserve one slot for each when capacity allows.
    if 1 < len(focused) <= top_k:
        for evidence_id in sorted(focused):
            options = [
                item for item in ranked
                if item[1] == evidence_id
            ]
            if options:
                selected_ids.append(options[0][2])

    for score, evidence_id, fact_id, matches in ranked:
        if len(selected_ids) >= top_k:
            break
        if fact_id not in selected_ids:
            selected_ids.append(fact_id)

    # When the question explicitly identifies two or more fact
    # properties, avoid supplying unrelated extra facts to the LLM.
    # Keep this filter only if every focused evidence source is covered.
    matched_ids = {
        fact_id
        for score, evidence_id, fact_id, matches in ranked
        if matches > 0
    }

    explicit_ids = [
        fact_id for fact_id in selected_ids
        if fact_id in matched_ids
    ]

    covered_evidence = {
        original_index[fact_id].evidence_id
        for fact_id in explicit_ids
    }

    if (
        len(explicit_ids) >= 2
        and focused <= covered_evidence
    ):
        selected_ids = explicit_ids

    return [
        original_index[fact_id]
        for fact_id in selected_ids
    ]


def search_discovered_facts(
    registry: EvidenceFactRegistry,
    discovered_evidence: list[str],
    question: str,
    *,
    top_k: int = 3,
):
    """Return canonical server facts selected by keyword/n-gram retrieval."""
    if not question.strip() or top_k < 1:
        return []

    allowed = set(discovered_evidence)
    public = registry.public_facts(discovered_evidence)
    if not public:
        return []

    titles = {
        evidence.id: evidence.title
        for evidence in registry.case.evidence
    }

    aliases = {
        "ev_access_log": ("출입", "입실", "인증", "카드"),
        "ev_usb_log": ("usb", "유에스비", "연결", "감사"),
    }

    indexed = [
        IndexFact(
            evidence_id=f.evidence_id,
            fact_id=f.fact_id,
            source_text=f.source_text,
            evidence_type={
                "objective_record": "objective",
                "physical_observation": "visual_observation",
                "statement": "user_statement",
            }[f.source_kind],
            verification_status=(
                "unverified"
                if f.source_kind == "statement"
                else "verified"
            ),
            source_label=titles.get(f.evidence_id, ""),
            search_terms=(
                str(f.subject),
                str(f.predicate),
                *aliases.get(f.evidence_id, ()),
            ),
        )
        for f in public
    ]

    query = question.casefold()
    multi = (
        ("usb" in query or "유에스비" in query)
        and ("출입" in query or "카드" in query)
    )
    time_question = any(
        term in query
        for term in ("언제", "몇 시", "몇시", "시각", "시간")
    )

    results = EvidenceRetriever(indexed).retrieve(
        question,
        allowed,
        top_k=len(indexed),
        minimum_score=0.01 if multi else 0.04,
        relative_score_cutoff=0.20 if multi else 0.25,
    )

    originals = {
        (f.evidence_id, f.fact_id): f for f in public
    }

    def priority(result):
        fact = originals[(result.evidence_id, result.fact_id)]
        prefer_time = time_question or multi
        return (
            1 if prefer_time and fact.value_type == "time" else 0,
            result.score,
        )

    ranked = sorted(results, key=priority, reverse=True)
    selected = []

    if multi and top_k >= 2:
        for evidence_id in ("ev_access_log", "ev_usb_log"):
            matches = [
                item for item in ranked
                if item.evidence_id == evidence_id
            ]
            if matches:
                selected.append(matches[0])

    for item in ranked:
        if len(selected) >= top_k:
            break
        if item not in selected:
            selected.append(item)

    selected = _predicate_rerank(
        registry,
        public,
        indexed,
        titles,
        discovered_evidence,
        question,
        top_k,
        selected,
    )

    # Revalidate against the authoritative server registry.
    canonical = registry.validate_selection(
        [item.fact_id for item in selected],
        discovered_evidence,
    )

    for result, fact in zip(selected, canonical):
        if (
            result.evidence_id != fact.evidence_id
            or result.fact_id != fact.fact_id
            or result.source_text != fact.source_text
        ):
            raise ValueError("RAG result differs from canonical evidence")

    return canonical
