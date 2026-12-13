from __future__ import annotations

import json
import re
from collections import Counter

from persona_v5 import (
    PersonaV5PromptBuilder,
    dialogue_quality_issues,
)

from alibi_grounding import (
    build_alibi_context,
    alibi_issues,
)

from optimized_suspect_personas import (
    grounding_issues,
)

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


class ValidatedPersonaPromptBuilder(
    PersonaV5PromptBuilder
):

    def build(self, invocation):

        messages = super().build(invocation)

        payload = json.loads(
            messages[0]["content"]
        )

        payload["structured_alibi"] = (
            build_alibi_context(
                invocation.agent_id,
                invocation.user_message,
            )
        )

        payload["rules"].extend([
            "structured_alibi는 자신의 기존 진술이다.",
            "객관적인 사건 증거와 기존 진술을 혼동하지 않는다.",
            "질문이 특정 행동의 시각을 요구하면 해당 시각을 먼저 답한다.",
            "관련된 시각이 제공되어 있다면 모른다고 답하지 않는다.",
            "확인되지 않은 시스템 오류를 사실처럼 주장하지 않는다.",
            "인물마다 지정된 말투를 일관되게 유지한다.",
            "추궁 질문에는 현재 알려진 관련 행동과 사실을 활용한다.",
            "인물의 성격이나 응답 규칙을 직접 설명하지 않는다.",
        ])

        payload["rules"] = list(
            dict.fromkeys(payload["rules"])
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages


def validate_reply(
    reply,
    question,
    suspect_id,
    discovered,
    finish_reason=None,
):

    issues = []

    issues.extend(
        dialogue_quality_issues(
            reply,
            question,
            suspect_id,
        )
    )

    issues.extend(
        alibi_issues(
            suspect_id,
            question,
            reply,
        )
    )

    issues.extend(
        grounding_issues(
            reply,
            discovered,
        )
    )

    if finish_reason not in (
        None, "stop"
    ):
        issues.append(
            "incomplete_generation"
        )

    if suspect_id == "park-minho":
        if re.search(
            r"(?:해요|몰라요|했어요|"
            r"아니에요|있어요)"
            r"[.!?]?\s*$",
            reply.strip(),
        ):
            issues.append(
                "practical_speech_mismatch"
            )

    if re.search(
        r"제공된 정보와 규칙|"
        r"내부 설정이나 증거|"
        r"직설적이고 실무적인.{0,25}담당자",
        reply,
    ):
        issues.append(
            "role_break_or_meta_response"
        )

    return sorted(set(issues))


def make_correction_prompt(
    prompt,
    issues,
):

    messages = [
        dict(message)
        for message in prompt
    ]

    payload = json.loads(
        messages[0]["content"]
    )

    payload["validation_correction"] = {
        "instruction": (
            "이전 생성은 검증에 실패했다. "
            "현재 질문에 처음부터 다시 답한다. "
            "오류 수정 과정이나 검사 규칙을 "
            "사용자에게 설명하지 않는다."
        ),
        "error_categories": list(issues),
        "requirements": [
            "구조화된 기존 진술을 우선 확인한다.",
            "질문이 요구하는 행동과 시각을 정확히 연결한다.",
            "발견된 증거와 개인 진술을 구분한다.",
            "인물별 말투를 자연스럽게 유지한다.",
            "새로운 사실을 만들지 않는다.",
        ],
    }

    messages[0]["content"] = json.dumps(
        payload,
        ensure_ascii=False,
    )

    return messages


def safe_reply(suspect_id):

    replies = {
        "yoon-seojin": (
            "그 부분은 정확하게 답변하기 어렵습니다. "
            "질문을 조금 더 구체적으로 해주시겠습니까?"
        ),
        "park-minho": (
            "지금은 정확하게 답하기 어렵습니다. "
            "어떤 부분인지 다시 물어보십시오."
        ),
        "choi-harin": (
            "그 부분은 지금 정확하게 "
            "말씀드리기 어려워요."
        ),
    }

    return replies.get(
        suspect_id,
        "정확하게 답변하기 어렵습니다.",
    )


class ValidatedPersonaTransport:

    def __init__(self, base_transport):

        self.base = base_transport
        self.provider = base_transport.provider
        self.model = base_transport.model

        self.stats = Counter()

    def public_status(self):

        return {
            **self.base.public_status(),
            "persona_v5_validation_enabled": True,
            "validation_statistics": dict(
                self.stats
            ),
        }

    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        suspect_id = invocation.agent_id
        question = invocation.user_message

        discovered = {
            item["id"]
            for item in invocation.public_evidence
        }

        total_latency = 0
        total_usage = Counter()

        current_prompt = prompt

        for attempt in range(2):

            self.stats["generation_attempts"] += 1

            try:
                output = (
                    self.base.generate_suspect_reply(
                        invocation,
                        current_prompt,
                        intent,
                    )
                )

            except Exception:
                self.stats["transport_errors"] += 1
                break

            total_latency += (
                output.latency_ms or 0
            )

            total_usage.update(
                output.usage_metadata
            )

            issues = validate_reply(
                output.reply,
                question,
                suspect_id,
                discovered,
                output.finish_reason,
            )

            if not issues:

                self.stats[
                    "first_pass"
                    if attempt == 0
                    else "retry_pass"
                ] += 1

                return output.model_copy(
                    update={
                        "latency_ms": total_latency,
                        "usage_metadata": dict(
                            total_usage
                        ),
                    }
                )

            for issue in issues:

                self.stats[
                    "flag_" + issue
                ] += 1

            if attempt == 0:

                self.stats["retry_requests"] += 1

                current_prompt = (
                    make_correction_prompt(
                        prompt,
                        issues,
                    )
                )

        self.stats["guard_fallback"] += 1

        return AgentTransportOutput(
            reply=safe_reply(suspect_id),
            provider="rules",
            model="persona-v5-validation-fallback",
            mode="rules",
            latency_ms=total_latency,
            usage_metadata=dict(total_usage),
        )
