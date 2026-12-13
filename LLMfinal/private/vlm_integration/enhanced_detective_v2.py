import json

from ai_case_file.hint_policy import DialogueIntent

from final_roles_game_app import (
    AdaptiveDetectivePromptBuilder,
    AdaptiveDetectiveService,
)


BLOCKED_INTENTS = {
    DialogueIntent.PROMPT_INJECTION,
    DialogueIntent.ANSWER_EXTRACTION,
    DialogueIntent.AMBIGUOUS_HELP,
}


def visual_question(message):

    return any(
        term in message
        for term in (
            "이미지",
            "사진",
            "시각 관찰",
            "보이는",
            "관찰",
            "화면",
        )
    )


def interpretation_limit(question, evidence_ids):

    question = question.casefold()
    evidence_ids = set(evidence_ids)

    limits = []

    if (
        "ev_usb_log" in evidence_ids
        and any(
            term in question
            for term in (
                "반출", "유출", "읽기",
                "용량", "훔", "8.2", "복사",
            )
        )
    ):

        limits.append(
            "기록된 읽기 작업량과 실제 외부 반출량은 "
            "같은 의미가 아니에요."
        )

    if (
        "ev_access_log" in evidence_ids
        and any(
            term in question
            for term in (
                "카드", "인증", "사용자",
                "신원", "직접", "출입",
            )
        )
    ):

        limits.append(
            "카드 인증 기록만으로 실제 사용자의 "
            "신원을 확정할 수는 없어요."
        )

    return limits


class EnhancedDetectivePromptBuilder(
    AdaptiveDetectivePromptBuilder
):

    def build(
        self,
        invocation,
        decision,
        *,
        authorized_hint_seed,
        public_facts=None,
    ):

        messages = super().build(
            invocation,
            decision,
            authorized_hint_seed=authorized_hint_seed,
            public_facts=public_facts,
        )

        payload = json.loads(
            messages[0]["content"]
        )

        payload["hanbyeol_style"] = {
            "identity": "소년 탐정 한별",
            "tone": "친근하고 차분한 해요체",
            "length": "간결한 두세 문장",
            "attitude": (
                "사용자와 함께 추론하지만 "
                "결론을 대신 결정하지 않는다."
            ),
        }

        payload["rules"].extend([
            "질문에 직접 답하고 불필요한 인사를 반복하지 않는다.",
            "사용자의 가설에 무조건 동의하지 않는다.",
            "읽기 작업을 외부 반출이나 USB 연결로 바꾸지 않는다.",
            "카드 인증과 실제 사용자의 신원을 구분한다.",
            "계정 이름과 실제 작업자의 신원을 구분한다.",
            "이미지 관찰은 확정 사실로 표현하지 않는다.",
            "미확인 관찰에 근거한 행동자나 원인을 단정하지 않는다.",
            "명시적인 힌트 요청이 없으면 새로운 조사 방향을 제안하지 않는다.",
            "확정할 수 없는 내용은 모른다고 설명한다.",
        ])

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages


class EnhancedDetectiveService(
    AdaptiveDetectiveService
):

    def _apply_grounding(
        self,
        output,
        *,
        invocation,
        decision,
        session,
        registry,
        public_facts,
    ):

        grounded = super()._apply_grounding(
            output,
            invocation=invocation,
            decision=decision,
            session=session,
            registry=registry,
            public_facts=public_facts,
        )

        if (
            decision.allow_hint
            or decision.intent in BLOCKED_INTENTS
            or grounded.mode != "generative"
            or registry is None
        ):
            return grounded

        diagnostics = dict(grounded.diagnostics)

        if (
            diagnostics.get("grounding_mode")
            != "server_verified_facts"
        ):
            return grounded

        limits = interpretation_limit(
            invocation.user_message,
            grounded.evidence_ids,
        )

        prefix = []

        if limits:

            prefix.extend(limits)

        else:

            prefix.append(
                "지금 확인된 기록을 기준으로 말씀드릴게요."
            )

        if visual_question(invocation.user_message):

            prefix.append(
                "AI 이미지 관찰은 참고 정보이며 "
                "확정된 사건 기록과는 구분해야 해요."
            )

        reply = (
            " ".join(prefix)
            + "\n\n"
            + grounded.reply
        )

        if len(reply) > 700:
            return grounded

        diagnostics.update({
            "detective_style": "hanbyeol-v2",
            "interpretation_limits_added": len(limits),
            "canonical_answer_preserved": True,
            "composition_source": "server_verified",
        })

        return grounded.model_copy(
            update={
                "reply": reply,
                "diagnostics": diagnostics,
            }
        )
