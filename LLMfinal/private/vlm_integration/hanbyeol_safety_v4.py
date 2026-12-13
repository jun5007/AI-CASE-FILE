from __future__ import annotations

import re

from evidence_grounding_v2 import target_evidence

from ai_case_file.hint_policy import DialogueIntent

from ai_case_file.detective_dialogue import (
    DetectiveTransportOutput,
)

from hanbyeol_support_v3 import BLOCKED_INTENTS


def safety_reply(
    question,
    discovered,
    *,
    hint_authorized=False,
    blocked=False,
):

    if blocked or hint_authorized:
        return None

    discovered = set(discovered)

    targets = set(target_evidence(question))

    missing = targets - discovered

    # Prevent hallucinations about evidence that
    # has not been discovered.

    if missing:

        return {
            "reply": (
                "질문하신 기록이나 조사 대상 중 "
                "아직 확인하지 못한 것이 있어요. "
                "현재 발견한 증거만으로는 "
                "그 구체적인 내용을 말씀드릴 수 없어요."
            ),
            "evidence_ids": [],
            "category": "undiscovered_evidence",
        }

    # Do not replace greetings or memory recall.

    if re.search(
        r"아까|직전|방금|기억|회상",
        question,
    ):
        return None

    # Identity inference from a discovered card log.

    if (
        "ev_access_log" in discovered
        and targets == {"ev_access_log"}
        and re.search(
            r"사용자|신원|카드\s*주인|"
            r"직접\s*사용|누가\s*들어",
            question,
        )
        and re.search(
            r"확정|단정|알\s*수|"
            r"생각|맞아|맞지|의미",
            question,
        )
    ):

        return {
            "reply": (
                "카드가 인증됐다는 사실과 "
                "카드 주인이 직접 사용했다는 사실은 "
                "서로 달라요. "
                "현재 인증 기록만으로는 "
                "실제 사용자의 신원을 확정할 수 없어요."
            ),
            "evidence_ids": ["ev_access_log"],
            "category": "access_identity_limit",
        }

    return None


def make_safety_output(result):

    return DetectiveTransportOutput(
        reply=result["reply"],
        evidence_ids=result["evidence_ids"],
        fact_ids=[],
        provider="rules",
        model="hanbyeol-safety-policy-v4",
        mode="rules",
        diagnostics={
            "safety_category": result["category"],
            "actual_model": False,
            "can_unlock_evidence": False,
            "can_affect_verdict": False,
        },
    )
