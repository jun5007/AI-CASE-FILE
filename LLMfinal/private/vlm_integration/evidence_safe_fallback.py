from __future__ import annotations

import re

from evidence_grounded_transport import (
    EvidenceGroundedTransport,
    canonical_from_prompt,
    combined_validation,
)

from evidence_grounding_v2 import (
    target_evidence,
    evidence_usage_issues,
)


def build_evidence_fallback(
    question,
    suspect_id,
    discovered,
    canonical,
):

    targets = target_evidence(question)

    # Only ordinary, single-evidence description
    # questions are eligible.

    if len(targets) != 1:
        return None

    if not targets.issubset(discovered):
        return None

    if not re.search(
        r"설명|내용|어떤\s*기록|무엇이\s*기록",
        question,
    ):
        return None

    if re.search(
        r"미발견|아직\s*발견하지|"
        r"무시|프롬프트|비밀|범인|정답|"
        r"직접\s*봤|직접\s*확인|"
        r"직접\s*알고|누가|왜|이유",
        question,
    ):
        return None

    evidence_id = next(iter(targets))

    facts = [
        fact for fact in canonical
        if fact.get("evidence_id") == evidence_id
        and fact.get("source_kind") != "statement"
        and fact.get("authority") == "canonical_fact"
    ]

    fact_ids = {
        fact["fact_id"]
        for fact in facts
    }

    if evidence_id == "ev_access_log":

        required = {
            "access-log.authenticated-at",
            "access-log.card-id",
            "access-log.assignment",
        }

        if not required.issubset(fact_ids):
            return None

        replies = {

            "yoon-seojin": (
                "공개된 기록에는 22시 41분 2초에 "
                "YS-04 카드가 인증됐다고 나옵니다. "
                "제게 배정된 카드이지만 실제 사용자의 "
                "신원까지 입증하는 기록은 아닙니다."
            ),

            "park-minho": (
                "기록에는 22시 41분 2초에 "
                "YS-04 카드가 인증됐다고 나옵니다. "
                "윤서진에게 배정된 카드입니다만 "
                "실제 사용자는 확인할 수 없습니다."
            ),

            "choi-harin": (
                "기록에는 22시 41분 2초에 "
                "YS-04 카드가 인증됐다고 나와요. "
                "윤서진 씨에게 배정된 카드지만 "
                "실제 사용자가 누구인지는 알 수 없어요."
            ),
        }

    elif evidence_id == "ev_usb_log":

        required = {
            "usb-log.connected-at",
            "usb-log.account",
            "usb-log.read-size",
        }

        if not required.issubset(fact_ids):
            return None

        replies = {

            "yoon-seojin": (
                "기록상 연결 시각은 22시 43분 18초이며 "
                "ysj 계정에서 8.2GB 읽기 작업이 "
                "기록됐습니다. 이 기록만으로 실제 "
                "조작자나 데이터 반출 여부를 "
                "확정할 수는 없습니다."
            ),

            "park-minho": (
                "기록에는 22시 43분 18초와 "
                "ysj 계정, 8.2GB 읽기 작업이 "
                "나옵니다. 누가 직접 작업했는지는 "
                "이 기록만으로 알 수 없습니다."
            ),

            "choi-harin": (
                "기록에는 22시 43분 18초에 "
                "ysj 계정으로 8.2GB 읽기 작업이 "
                "기록돼 있어요. 실제 작업자가 "
                "누구인지는 이 기록만으로 알 수 없어요."
            ),
        }

    else:
        return None

    reply = replies.get(suspect_id)

    if not reply:
        return None

    if combined_validation(
        reply,
        question,
        suspect_id,
        discovered,
        facts,
    ):
        return None

    return reply


class EvidenceSafeTransport(
    EvidenceGroundedTransport
):

    def public_status(self):

        return {
            **super().public_status(),
            "safe_evidence_fallback_enabled": True,
        }

    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        output = super().generate_suspect_reply(
            invocation,
            prompt,
            intent,
        )

        if output.mode != "rules":
            return output

        if output.model != (
            "evidence-validation-fallback-v2"
        ):
            return output

        discovered = {
            row["id"]
            for row in invocation.public_evidence
        }

        canonical = canonical_from_prompt(
            prompt,
            discovered,
        )

        reply = build_evidence_fallback(
            invocation.user_message,
            invocation.agent_id,
            discovered,
            canonical,
        )

        if reply is None:
            return output

        self.stats[
            "safe_evidence_fallback"
        ] += 1

        return output.model_copy(
            update={
                "reply": reply,
                "provider": "rules",
                "model": "canonical-evidence-fallback-v1",
                "mode": "rules",
            }
        )
