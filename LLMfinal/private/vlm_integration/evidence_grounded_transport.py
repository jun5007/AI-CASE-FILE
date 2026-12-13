from __future__ import annotations

import json
from collections import Counter

from persona_validation_v2 import (
    ImprovedPersonaTransport,
    improved_validate,
    latest_assistant,
    grounded_fallback,
)

from validated_persona_v5 import (
    make_correction_prompt,
)

from evidence_grounding_v2 import (
    evidence_usage_issues,
    matched_fact_ids,
    target_evidence,
)

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


def canonical_from_prompt(prompt, discovered):

    payload = json.loads(
        prompt[0]["content"]
    )

    return [
        fact
        for fact in payload.get(
            "retrieved_canonical_facts", []
        )
        if fact.get("evidence_id") in discovered
        and fact.get("source_kind") != "statement"
        and fact.get("authority") == "canonical_fact"
    ]


def combined_validation(
    reply,
    question,
    suspect_id,
    discovered,
    canonical,
    finish_reason=None,
    previous_reply=None,
):

    issues = set(improved_validate(
        reply,
        question,
        suspect_id,
        discovered,
        finish_reason,
        previous_reply,
    ))

    issues.update(evidence_usage_issues(
        question,
        reply,
        canonical,
    ))

    return sorted(issues)


def evidence_correction(prompt, issues, canonical):

    messages = make_correction_prompt(
        prompt,
        issues,
    )

    payload = json.loads(
        messages[0]["content"]
    )

    requirements = payload[
        "validation_correction"
    ]["requirements"]

    requirements.extend([
        "이전 알리바이만 반복하지 말고 현재 질문에 답한다.",
        "검색된 객관적 기록의 구체적 내용을 활용한다.",
        "기록의 시각, 계정, 식별자, 수치를 혼동하지 않는다.",
        "기록을 자신의 직접 경험으로 주장하지 않는다.",
        "카드 인증은 실제 사용자의 신원을 확정하지 않는다.",
        "USB 읽기 작업량은 데이터 반출량과 동일하지 않다.",
        "인물별 말투를 자연스럽게 유지한다.",
    ])

    payload["evidence_correction"] = {
        "available_facts": canonical,
        "invent_new_facts": False,
    }

    messages[0]["content"] = json.dumps(
        payload,
        ensure_ascii=False,
    )

    return messages


class EvidenceGroundedTransport(
    ImprovedPersonaTransport
):

    def public_status(self):

        return {
            **super().public_status(),
            "evidence_grounding_version": "v2",
            "evidence_usage_validation": True,
            "maximum_generation_attempts": 2,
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
            row["id"]
            for row in invocation.public_evidence
        }

        canonical = canonical_from_prompt(
            prompt,
            discovered,
        )

        targets = target_evidence(question)

        relevant = [
            fact for fact in canonical
            if fact["evidence_id"] in targets
        ]

        previous = latest_assistant(invocation)

        total_latency = 0
        total_usage = Counter()

        current_prompt = prompt

        if relevant:
            self.stats[
                "questions_with_retrieved_evidence"
            ] += 1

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
                output.usage_metadata or {}
            )

            issues = combined_validation(
                output.reply,
                question,
                suspect_id,
                discovered,
                canonical,
                output.finish_reason,
                previous,
            )

            if not issues:

                self.stats[
                    "first_pass"
                    if attempt == 0
                    else "retry_pass"
                ] += 1

                if relevant:

                    matched = matched_fact_ids(
                        output.reply,
                        relevant,
                    )

                    if matched:
                        self.stats[
                            "accepted_replies_with_fact_mentions"
                        ] += 1

                    self.stats[
                        "matched_canonical_facts"
                    ] += len(set(matched))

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

                current_prompt = evidence_correction(
                    prompt,
                    issues,
                    relevant,
                )

        self.stats["guard_fallback"] += 1

        reply, grounded = grounded_fallback(
            suspect_id,
            question,
            discovered,
        )

        self.stats[
            "grounded_alibi_fallback"
            if grounded
            else "generic_fallback"
        ] += 1

        return AgentTransportOutput(
            reply=reply,
            provider="rules",
            model=(
                "grounded-alibi-fallback-v2"
                if grounded
                else "evidence-validation-fallback-v2"
            ),
            mode="rules",
            latency_ms=total_latency,
            usage_metadata=dict(total_usage),
        )
