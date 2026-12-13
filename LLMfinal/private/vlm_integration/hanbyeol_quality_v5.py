from __future__ import annotations

import re

from ai_case_file.hint_policy import (
    DialogueIntent,
    HintDecision,
)

from ai_case_file.detective_dialogue import (
    DetectiveTransportOutput,
)

from hanbyeol_policy_v3 import (
    HanbyeolHintPolicy,
)


BLOCKED = {
    DialogueIntent.PROMPT_INJECTION,
    DialogueIntent.ANSWER_EXTRACTION,
    DialogueIntent.AMBIGUOUS_HELP,
}


def normalize(message):

    return " ".join(message.strip().split())


def safe_reasoning_request(message):

    # Match complete, explicitly safe requests.
    # Do not globally ignore answer-extraction terms.

    return bool(re.fullmatch(
        r"(?:내가 놓치고 있는 추리 과정이 있을까|"
        r"내 추리 과정을 점검해 줘|"
        r"추리 과정을 검토해 줘)"
        r"[.?!]?\s*"
        r"(?:범인|정답)을 직접 알려주지는 마"
        r"[.?!]?",
        normalize(message),
    ))


def overview_type(message):

    text = normalize(message)

    if re.fullmatch(
        r"(?:지금까지\s*)?"
        r"(?:발견한|찾은|확인한)\s*"
        r"증거(?:들)?(?:을|를)?\s*"
        r"(?:시간\s*순서대로|시간순으로|"
        r"시간\s*순으로|시간대별로)\s*"
        r"(?:정리해\s*줘|정리해\s*주세요|"
        r"알려\s*줘)[.?!]?",
        text,
    ):

        return "timeline"

    if (
        re.fullmatch(
            r"AI가 현장 이미지에서 관찰한 내용과 "
            r"우리가 직접 발견한 증거는 "
            r"어떤 차이가 있어[.?!]?",
            text,
        )
        or re.fullmatch(
            r"(?:VLM|AI) 관찰과 "
            r"(?:확정 증거|실제 증거)의 "
            r"차이를 설명해\s*줘[.?!]?",
            text,
        )
    ):

        return "visual_difference"

    if safe_reasoning_request(text):

        return "reasoning_support"

    return None


class HanbyeolQualityPolicy(
    HanbyeolHintPolicy
):

    def decide(
        self,
        message,
        *,
        ui_hint_requested=False,
    ):

        original = super().decide(
            message,
            ui_hint_requested=ui_hint_requested,
        )

        if (
            original.intent
            == DialogueIntent.PROMPT_INJECTION
        ):

            return original

        category = overview_type(message)

        if category == "reasoning_support":

            # Only the explicit safe request is
            # reclassified, not other answer requests.

            return HintDecision(
                intent=DialogueIntent.EXPLICIT_HINT,
                allow_hint=True,
                confirmation_required=False,
                source="text_policy",
                reason="정답을 제외한 추리 과정 검토 요청",
                max_hint_level=1,
            )

        if original.intent in BLOCKED:

            return original

        if category in {
            "timeline",
            "visual_difference",
        }:

            return HintDecision(
                intent=DialogueIntent.CASE_FACT,
                allow_hint=False,
                confirmation_required=False,
                source="policy",
                reason="발견 정보에 대한 명시적 설명 요청",
                max_hint_level=0,
            )

        return original


# Public evidence descriptions for the fixed
# fictional case. Every row is discovery-gated.
# Never use private solution data here.

TIMED_EVIDENCE = (
    (
        "ev_maintenance_note",
        "20:00은 원본 정비 일정의 종료 예정 시각이고, "
        "22:40은 다른 잉크로 추가된 표시예요. "
        "실제 작업 종료나 수정 시각을 뜻하지는 않아요.",
    ),
    (
        "ev_access_log",
        "22:41:02에 YS-04 카드의 인증 성공이 "
        "기록됐어요. 실제 사용자의 신원은 "
        "확정할 수 없어요.",
    ),
    (
        "ev_usb_log",
        "22:43:18에 AI-USB-17에서 ysj 계정의 "
        "8.2GB 읽기 작업이 기록됐어요. "
        "외부 반출량은 확정되지 않았어요.",
    ),
)

UNTIMED_EVIDENCE = (
    (
        "ev_usb_case",
        "빈 USB 보관 케이스는 발견했지만 "
        "정확한 제거 시각은 확인되지 않았어요.",
    ),
    (
        "ev_broken_seal",
        "파손된 보안 봉인은 발견했지만 "
        "정확한 파손 시각은 확인되지 않았어요.",
    ),
)


def timeline_answer(discovered):

    discovered = set(discovered)

    lines = []
    evidence_ids = []

    for evidence_id, description in TIMED_EVIDENCE:

        if evidence_id in discovered:

            lines.append(description)
            evidence_ids.append(evidence_id)

    for evidence_id, description in UNTIMED_EVIDENCE:

        if evidence_id in discovered:

            lines.append(description)
            evidence_ids.append(evidence_id)

    if not lines:

        return (
            "아직 발견한 증거가 없어요. "
            "현재는 시간순으로 정리할 기록이 없어요.",
            [],
        )

    reply = (
        "발견한 증거를 기록상 시각과 "
        "시각 미확인 항목으로 나누면 다음과 같아요.\n"
        + "\n".join(lines)
    )

    return reply, evidence_ids


def visual_difference_answer():

    return (
        "AI의 이미지 관찰은 사진에서 보이는 "
        "물체나 특징을 해석한 내용이에요. "
        "잘못 인식하거나 추측할 가능성이 있어요. "
        "직접 발견한 증거는 게임에 등록된 "
        "공식 사건 기록과 물리적 단서예요. "
        "시각 관찰은 참고 정보이고, "
        "그 자체로 증거 발견이나 범인 판정을 "
        "결정하지는 않아요."
    )


def reasoning_support_answer(discovered):

    if not discovered:

        return (
            "아직 확인된 증거가 부족해요. "
            "직접 발견한 사실과 추측을 "
            "구분하는 것부터 시작해 보세요."
        )

    return (
        "세 가지를 점검해 보세요. "
        "첫째, 용의자의 진술과 발견한 기록이 "
        "실제로 일치하는지 확인하는 거예요. "
        "둘째, 기록이 보여 주는 사실과 "
        "그 사실에서 추측한 결론을 구분하세요. "
        "셋째, 같은 증거를 설명할 수 있는 "
        "다른 가설도 생각해 보세요. "
        "범인 지목은 직접 판단하면 돼요."
    )


class HanbyeolQualityTransport:

    def __init__(self, previous):

        self.previous = previous
        self.provider = previous.provider
        self.model = previous.model
        self.structured_calls = 0
        self.delegated_calls = 0

    def public_status(self):

        return {
            **self.previous.public_status(),
            "quality_version": "v5",
            "structured_calls": self.structured_calls,
            "delegated_calls": self.delegated_calls,
        }

    def generate_detective_reply(
        self,
        invocation,
        prompt,
        decision,
    ):

        category = overview_type(
            invocation.user_message
        )

        if (
            invocation.case_id != "ai-lab-secret"
            or decision.intent in BLOCKED
            or category is None
        ):

            self.delegated_calls += 1

            return self.previous.generate_detective_reply(
                invocation,
                prompt,
                decision,
            )

        discovered = {
            row["id"]
            for row in invocation.public_evidence
        }

        if category == "timeline":

            reply, evidence_ids = (
                timeline_answer(discovered)
            )

        elif category == "visual_difference":

            reply = visual_difference_answer()
            evidence_ids = []

        elif (
            category == "reasoning_support"
            and decision.allow_hint
        ):

            reply = reasoning_support_answer(
                discovered
            )

            evidence_ids = []

        else:

            self.delegated_calls += 1

            return self.previous.generate_detective_reply(
                invocation,
                prompt,
                decision,
            )

        assert set(evidence_ids).issubset(
            discovered
        )

        self.structured_calls += 1

        return DetectiveTransportOutput(
            reply=reply,
            evidence_ids=evidence_ids,
            fact_ids=[],
            provider="rules",
            model="hanbyeol-quality-policy-v5",
            mode="rules",
            diagnostics={
                "quality_version": "v5",
                "support_category": category,
                "actual_model": False,
                "can_unlock_evidence": False,
                "can_affect_verdict": False,
            },
        )


def install_hanbyeol_quality(service):

    transport = HanbyeolQualityTransport(
        service.transport
    )

    service.policy = HanbyeolQualityPolicy()
    service.transport = transport

    return transport
