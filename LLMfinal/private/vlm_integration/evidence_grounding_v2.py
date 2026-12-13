from __future__ import annotations

import json
import re
import time
from copy import deepcopy

from persona_validation_v2 import (
    ImprovedPersonaPromptBuilder,
)


EVIDENCE_PATTERNS = {
    "ev_access_log": (
        r"출입\s*(?:카드|기록|로그|인증)|"
        r"카드\s*(?:리더|기록|인증)|"
        r"YS-04|22:41"
    ),
    "ev_usb_log": (
        r"USB\s*(?:사용|연결|기록|로그)|"
        r"감사\s*로그|읽기\s*작업|"
        r"8\.2\s*GB|22:43|데이터\s*반출"
    ),
    "ev_maintenance_note": (
        r"정비\s*(?:일정|기록|시간표)|"
        r"수정된\s*일정|22:40"
    ),
    "ev_usb_case": (
        r"보관\s*(?:케이스|슬롯)|"
        r"빈\s*USB|USB\s*케이스"
    ),
    "ev_broken_seal": (
        r"봉인|봉인\s*조각|보안\s*봉인"
    ),
}


def target_evidence(question):

    return {
        evidence_id
        for evidence_id, pattern
        in EVIDENCE_PATTERNS.items()
        if re.search(
            pattern,
            question,
            re.IGNORECASE,
        )
    }


def retrieval_scope(question, discovered):

    discovered = set(discovered)

    targets = target_evidence(question)

    if targets:
        return sorted(
            targets & discovered
        )

    # A personal alibi question does not automatically
    # require unrelated objective evidence.
    if (
        re.search(
            r"몇\s*시|언제|시각",
            question,
        )
        and re.search(
            r"퇴실|퇴근|작업.*끝|"
            r"순찰|처음.*진술",
            question,
        )
        and not re.search(
            r"증거|기록|로그|인증|모순",
            question,
        )
    ):
        return []

    return sorted(discovered)


class ScopedAdaptiveRAG:

    def __init__(self, delegate):

        self.delegate = delegate

    def retrieve(
        self,
        registry,
        discovered_evidence,
        question,
        *,
        top_k=3,
    ):

        start = time.monotonic()

        allowed = retrieval_scope(
            question,
            discovered_evidence,
        )

        if not allowed:

            return {
                "facts": [],
                "method": "scoped_none",
                "fallback_reason": None,
                "latency_seconds": (
                    time.monotonic() - start
                ),
                "threshold": getattr(
                    self.delegate,
                    "threshold",
                    None,
                ),
            }

        result = dict(
            self.delegate.retrieve(
                registry,
                allowed,
                question,
                top_k=top_k,
            )
        )

        result["facts"] = (
            registry.validate_selection(
                [
                    fact.fact_id
                    for fact in result["facts"]
                    if fact.evidence_id in allowed
                    and fact.source_kind != "statement"
                ],
                allowed,
            )
        )

        return result


FACT_ALIASES = {
    "access-log.authenticated-at": [
        r"22:41(?::02)?",
        r"22\s*시\s*41\s*분",
        r"(?:밤|오후)\s*10\s*시\s*41\s*분",
    ],
    "access-log.card-id": [
        r"YS\s*-\s*04",
        r"YS04",
    ],
    "access-log.assignment": [
        r"윤서진",
        r"(?:제|저의)\s*카드",
    ],
    "usb-log.connected-at": [
        r"22:43(?::18)?",
        r"22\s*시\s*43\s*분",
        r"(?:밤|오후)\s*10\s*시\s*43\s*분",
    ],
    "usb-log.account": [
        r"\bysj\b",
    ],
    "usb-log.read-size": [
        r"8\.2\s*GB",
        r"8\.2\s*기가",
    ],
    "maintenance.original-end": [
        r"20:00",
        r"20\s*시",
        r"오후\s*8\s*시",
    ],
    "maintenance.overwritten-time": [
        r"22:40",
        r"22\s*시\s*40\s*분",
    ],
    "usb-case.asset-id": [
        r"AI\s*-\s*USB\s*-\s*17",
    ],
    "usb-case.empty": [
        r"비어|빈\s*케이스|빈\s*보관",
    ],
    "seal.asset-id": [
        r"AI\s*-\s*USB\s*-\s*17",
    ],
    "seal.cut-direction": [
        r"안쪽|내부에서",
    ],
    "seal.release-method": [
        r"관리자\s*해제|내부\s*해제",
    ],
}


def matched_fact_ids(reply, facts):

    matched = []

    for fact in facts:

        fact_id = fact.get("fact_id")

        patterns = FACT_ALIASES.get(
            fact_id, []
        )

        if any(
            re.search(
                pattern,
                reply,
                re.IGNORECASE,
            )
            for pattern in patterns
        ):

            matched.append(fact_id)

    return matched


def evidence_usage_issues(
    question,
    reply,
    canonical,
):

    targets = target_evidence(question)

    if not targets:
        return []

    relevant = [
        fact for fact in canonical
        if fact.get("evidence_id") in targets
    ]

    if not relevant:
        return []

    # Do not force numerical repetition when the
    # question asks about interpretation or identity.
    broad_description = bool(
        re.search(
            r"설명|내용|무엇이\s*기록|"
            r"어떤\s*기록|기록.*알려",
            question,
        )
    )

    if not broad_description:
        return []

    if re.search(
        r"직접\s*알고|직접\s*봤|"
        r"직접\s*확인|누가|이유|왜|"
        r"미발견|아직\s*발견하지",
        question,
    ):
        return []

    matched = matched_fact_ids(
        reply,
        relevant,
    )

    required = min(2, len(relevant))

    if len(set(matched)) < required:
        return [
            "insufficient_retrieved_evidence_usage"
        ]

    return []


def strengthen_evidence_prompt(
    payload,
    question,
    suspect_id,
):

    payload = deepcopy(payload)

    targets = target_evidence(question)

    discovered = set(
        payload.get(
            "knowledge_boundary", {}
        ).get(
            "discovered_evidence_ids", []
        )
    )

    canonical = payload.get(
        "retrieved_canonical_facts", []
    )

    canonical = [
        fact for fact in canonical
        if fact.get("evidence_id") in discovered
        and fact.get("source_kind") != "statement"
    ]

    if targets:

        canonical = [
            fact for fact in canonical
            if fact.get("evidence_id") in targets
        ]

    payload[
        "retrieved_canonical_facts"
    ] = canonical

    instructions = [
        "객관적 기록과 개인의 기존 진술을 구분한다.",
        "질문에 관련된 기록이 검색되었다면 그 내용을 활용한다.",
        "기록 설명 질문에 기존 알리바이만 반복하지 않는다.",
        "검색된 기록을 자신이 직접 목격했다고 주장하지 않는다.",
        "미검증 시각 관찰은 객관적 기록보다 우선하지 않는다.",
    ]

    if canonical and targets:

        instructions.extend([
            "먼저 검색된 기록의 구체적인 내용을 설명한다.",
            "관련된 시각, 식별자, 계정, 수치 중 질문에 필요한 정보를 사용한다.",
            "그다음 해당 기록이 입증하는 범위와 개인 진술을 구분한다.",
            "모든 질문에 숫자를 반복할 필요는 없다.",
        ])

    if targets - discovered:

        instructions.append(
            "아직 발견되지 않은 대상의 기록은 "
            "공개된 객관적 자료가 없으므로 "
            "그 세부 내용을 만들어내지 않는다."
        )

    if "ev_access_log" in targets:

        instructions.append(
            "카드 배정과 인증 성공은 "
            "실제 사용자의 신원 및 "
            "문 개방을 확정하지 않는다."
        )

    if "ev_usb_log" in targets:

        instructions.append(
            "계정 및 읽기 작업량은 "
            "실제 조작자와 데이터 반출을 "
            "확정하지 않는다."
        )

    if suspect_id == "yoon-seojin":

        instructions.append(
            "기록의 기술적 의미와 "
            "입증 범위를 분석한다."
        )

    elif suspect_id == "park-minho":

        instructions.append(
            "정비 업무와 직접 확인한 사실을 "
            "공개된 기록과 구분해 답한다."
        )

    elif suspect_id == "choi-harin":

        instructions.append(
            "기록을 통해 알게 된 사실과 "
            "직접 목격한 사실을 구분하고 "
            "자연스러운 해요체를 유지한다."
        )

    payload["evidence_grounding_v2"] = {
        "requested_evidence": sorted(targets),
        "available_evidence": sorted(
            targets & discovered
        ),
        "canonical_fact_ids": [
            fact["fact_id"]
            for fact in canonical
        ],
        "instructions": instructions,
        "visual_authority": "unverified",
    }

    payload["rules"] = list(dict.fromkeys(
        payload.get("rules", [])
        + instructions
    ))

    return payload


class EvidenceGroundedPromptBuilder(
    ImprovedPersonaPromptBuilder
):

    def __init__(
        self,
        game,
        adaptive_rag,
        visual_retriever,
    ):

        super().__init__(
            game,
            ScopedAdaptiveRAG(adaptive_rag),
            visual_retriever,
        )

    def build(self, invocation):

        messages = super().build(invocation)

        payload = json.loads(
            messages[0]["content"]
        )

        payload = strengthen_evidence_prompt(
            payload,
            invocation.user_message,
            invocation.agent_id,
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        self.last_diagnostics.update({
            "evidence_grounding_version": "v2",
            "requested_evidence": payload[
                "evidence_grounding_v2"
            ]["requested_evidence"],
            "available_evidence": payload[
                "evidence_grounding_v2"
            ]["available_evidence"],
            "canonical_fact_ids": [
                fact["fact_id"]
                for fact in payload[
                    "retrieved_canonical_facts"
                ]
            ],
            "canonical_count": len(
                payload[
                    "retrieved_canonical_facts"
                ]
            ),
        })

        return messages
