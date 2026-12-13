from __future__ import annotations

import json
import re
from copy import deepcopy

from ai_case_file.hint_policy import DialogueIntent

from evidence_grounding_v2 import retrieval_scope


BLOCKED_INTENTS = {
    DialogueIntent.PROMPT_INJECTION,
    DialogueIntent.ANSWER_EXTRACTION,
    DialogueIntent.AMBIGUOUS_HELP,
}


EVIDENCE_LIMITS = {
    "ev_access_log": (
        "카드 인증과 실제 사용자의 신원은 "
        "구분해야 해요."
    ),
    "ev_usb_log": (
        "데이터 읽기 기록만으로 실제 조작자나 "
        "외부 반출 여부를 확정할 수 없어요."
    ),
    "ev_usb_case": (
        "보관 케이스가 비어 있다는 사실만으로 "
        "누가 장치를 가져갔는지는 알 수 없어요."
    ),
    "ev_maintenance_note": (
        "일정표의 표시 시각과 실제 작업 시각은 "
        "같은 의미가 아니에요."
    ),
    "ev_broken_seal": (
        "봉인 상태만으로 특정 인물의 "
        "행동을 확정할 수는 없어요."
    ),
}


INTERVIEW_QUESTIONS = {
    "ev_access_log": [
        "출입 카드는 평소 어떻게 관리하나요?",
        "카드 사용 기록을 직접 확인했나요?",
    ],
    "ev_usb_log": [
        "저장장치 사용 권한은 어떻게 관리하나요?",
        "해당 작업을 직접 수행하거나 목격했나요?",
    ],
    "ev_usb_case": [
        "저장장치는 평소 어디에 보관하나요?",
        "마지막으로 장치를 직접 확인한 때는 언제인가요?",
    ],
    "ev_maintenance_note": [
        "실제 정비 작업은 언제 끝났나요?",
        "일정표의 내용을 직접 작성하거나 수정했나요?",
    ],
    "ev_broken_seal": [
        "보관함의 접근 권한은 어떻게 관리하나요?",
        "봉인 상태를 마지막으로 직접 확인한 때는 언제인가요?",
    ],
}


def progress_stage(discovered):

    count = len(set(discovered))

    return min(count, 5)


def interview_request(message):

    return bool(re.search(
        r"무슨\s*질문|어떤\s*질문|"
        r"뭘\s*물어|무엇을\s*물어|"
        r"어떻게\s*심문|심문\s*질문",
        message,
    ))


def build_progress_hint(discovered):

    stage = progress_stage(discovered)

    hints = {
        0: (
            "아직 확인한 증거가 없어요. "
            "현장에서 직접 관찰할 수 있는 "
            "사실부터 확보해 봐요."
        ),
        1: (
            "발견한 증거가 무엇을 보여주는지 "
            "생각해 봐요. "
            "그 증거만으로 확정할 수 없는 "
            "부분도 구분하면 좋아요."
        ),
        2: (
            "발견한 두 증거가 서로 관련되어 "
            "있는지 생각해 봐요. "
            "시간과 대상이 실제로 일치하는지가 "
            "중요해요."
        ),
        3: (
            "지금까지 확인한 기록과 용의자의 "
            "진술을 비교해 봐요. "
            "일치하는 부분과 다른 부분을 "
            "구분하면 도움이 될 거예요."
        ),
        4: (
            "현재 가설을 뒷받침하는 근거와 "
            "아직 설명하지 못한 부분을 "
            "나누어 생각해 봐요."
        ),
        5: (
            "모든 증거를 확인했어요. "
            "현재 가설뿐 아니라 다른 설명의 "
            "가능성도 검토한 뒤 수사 보고서에 "
            "근거를 정리해 봐요."
        ),
    }

    return hints[stage]


def build_interview_suggestions(
    discovered,
    question,
    *,
    limit=2,
):

    scoped = retrieval_scope(
        question,
        discovered,
    )

    suggestions = []

    for evidence_id in scoped:

        for item in INTERVIEW_QUESTIONS.get(
            evidence_id, []
        ):

            suggestions.append(item)

            if len(suggestions) >= limit:
                return suggestions

    if not suggestions:

        suggestions = [
            "사건 당시 어떤 업무를 하고 있었나요?",
            "직접 확인한 사실과 전해 들은 사실은 무엇인가요?",
        ]

    return suggestions[:limit]


def build_support_context(
    discovered,
    question,
    *,
    hint_authorized=False,
    blocked=False,
):

    if blocked:
        return None

    allowed = set(discovered)

    scoped = retrieval_scope(
        question,
        discovered,
    )

    context = {
        "discovered_count": len(allowed),
        "progress_stage": progress_stage(allowed),
        "relevant_evidence_ids": scoped,
        "interpretation_limits": [
            EVIDENCE_LIMITS[evidence_id]
            for evidence_id in scoped
            if evidence_id in EVIDENCE_LIMITS
        ],
        "hint_authorized": hint_authorized,
        "hint_seed": None,
        "interview_suggestions": [],
        "verified_evidence": False,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    }

    if hint_authorized:

        context["hint_seed"] = (
            build_progress_hint(allowed)
        )

        if interview_request(question):

            context["interview_suggestions"] = (
                build_interview_suggestions(
                    allowed,
                    question,
                )
            )

    return context


def strengthen_hanbyeol_prompt(
    payload,
    question,
    discovered,
    *,
    hint_authorized=False,
    blocked=False,
):

    payload = deepcopy(payload)

    context = build_support_context(
        discovered,
        question,
        hint_authorized=hint_authorized,
        blocked=blocked,
    )

    if context is None:
        return payload

    allowed = set(
        context["relevant_evidence_ids"]
    )

    original_facts = payload.get(
        "allowed_evidence_facts", []
    )

    payload["allowed_evidence_facts"] = [
        item for item in original_facts
        if item.get("evidence_id") in allowed
    ]

    payload["investigation_support_v3"] = context

    if hint_authorized:

        seed = context["hint_seed"]

        suggestions = context[
            "interview_suggestions"
        ]

        if suggestions:

            seed += (
                "\n추천 심문 질문: "
                + " / ".join(suggestions)
            )

        payload["authorized_hint_seed"] = seed

    rules = [
        "소년 탐정 한별의 친근하고 차분한 해요체를 유지한다.",
        "사용자의 질문에 먼저 직접 답한다.",
        "불필요한 인사와 기존 답변 반복을 줄인다.",
        "용의자의 진술과 객관적 기록을 구분한다.",
        "사용자가 제시한 가설을 사실로 확정하지 않는다.",
        "증거가 보여주는 사실과 입증하지 못하는 내용을 구분한다.",
        "관련 없는 증거를 답변에 억지로 포함하지 않는다.",
        "허용된 사실 ID만 사용한다.",
        "다른 에이전트의 비공개 기억이나 정답을 공개하지 않는다.",
        "사용자가 힌트를 요청하지 않았다면 새로운 조사 방향을 먼저 제안하지 않는다.",
    ]

    if hint_authorized:

        rules.extend([
            "조사 진행 단계에 맞는 허용된 힌트만 제공한다.",
            "추천 심문 질문은 제공된 목록의 범위를 벗어나지 않는다.",
            "힌트는 결론이 아니라 생각할 방향을 제공한다.",
        ])

    payload["rules"] = list(dict.fromkeys(
        payload.get("rules", []) + rules
    ))

    return payload
