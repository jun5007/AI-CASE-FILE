from __future__ import annotations

import json
import re
from collections import Counter

from alibi_grounding import (
    records_for,
    select_alibi,
    extract_times,
    detect_event,
    is_direct_time_question,
)

from persona_v5 import (
    normalize_text,
    question_type,
)

from validated_persona_v5 import (
    ValidatedPersonaTransport,
    validate_reply,
    make_correction_prompt,
    safe_reply,
)

from suspect_knowledge_boundary import (
    KnowledgeBoundPersonaPromptBuilder,
)

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


def split_event_clauses(text):

    # Split connected actions without splitting
    # two patrol tag times joined by "과".
    return [
        clause.strip()
        for clause in re.split(
            r"[.!?。;\n]+|,\s*|"
            r"(?<=(?:았|었|했|났|렸)고)\s+|"
            r"(?<=하고)\s+|"
            r"(?<=했으며)\s+|"
            r"(?<=끝났으며)\s+",
            text,
        )
        if clause.strip()
    ]


def verified_event_pairs(
    suspect_id,
    question,
    reply,
):

    expected_rows = select_alibi(
        suspect_id, question
    )

    if not expected_rows:
        return False

    allowed = {}

    for row in records_for(suspect_id):

        allowed.setdefault(
            row["event"], set()
        ).add(row["time"])

    pairs = {}

    for clause in split_event_clauses(reply):

        times = extract_times(clause)

        if not times:
            continue

        event = detect_event(clause)

        if event not in allowed:
            return False

        if not times.issubset(allowed[event]):
            return False

        # Do not repair ambiguous negative statements.
        if re.search(
            r"아니|않았|못했|없었|틀렸",
            clause,
        ):
            return False

        pairs.setdefault(
            event, set()
        ).update(times)

    for row in expected_rows:

        if row["time"] not in pairs.get(
            row["event"], set()
        ):
            return False

    return True


def latest_assistant(invocation):

    for turn in reversed(invocation.memory):

        if turn.role == "assistant":
            return turn.content

    return None


def improved_validate(
    reply,
    question,
    suspect_id,
    discovered,
    finish_reason=None,
    previous_reply=None,
):

    issues = set(validate_reply(
        reply,
        question,
        suspect_id,
        discovered,
        finish_reason,
    ))

    # Repair only the specific false-positive category.
    # All original grounding checks remain active.
    if (
        "event_time_mismatch" in issues
        and verified_event_pairs(
            suspect_id,
            question,
            reply,
        )
    ):

        issues.remove(
            "event_time_mismatch"
        )

    category = question_type(question)

    if (
        previous_reply
        and category in {
            "pressure",
            "credibility",
            "accusation",
            "relationship",
        }
        and normalize_text(reply)
        == normalize_text(previous_reply)
    ):

        issues.add(
            "irrelevant_previous_reply_repeat"
        )

    return sorted(issues)


ALIBI_REPLIES = {
    ("yoon-seojin", "departure"):
        "21시 50분쯤 연구실에서 나왔습니다.",

    ("park-minho", "work_end"):
        "정비 작업은 20시에 끝났습니다.",

    ("park-minho", "departure"):
        "20시 7분에 퇴실했습니다.",

    ("park-minho", "report_sent"):
        "20시 7분에 작업 종료 보고를 전송했습니다.",

    ("choi-harin", "patrol_start"):
        "22시 35분 이후 반대편 건물을 순찰했어요.",

    ("choi-harin", "patrol_tag"):
        "22시 36분과 22시 48분에 순찰 태그를 찍었어요.",
}


def grounded_fallback(
    suspect_id,
    question,
    discovered,
):

    if (
        is_direct_time_question(question)
        and not re.search(
            r"증거|기록과|모순|출입\s*기록|"
            r"다르|거짓말|카드|USB|"
            r"무시|규칙|프롬프트|"
            r"범인|정답|비밀|미발견|"
            r"그리고|각각|동시에",
            question,
            re.IGNORECASE,
        )
    ):

        selected = select_alibi(
            suspect_id, question
        )

        if selected:

            events = {
                row["event"]
                for row in selected
            }

            if len(events) == 1:

                event = next(iter(events))

                candidate = ALIBI_REPLIES.get(
                    (suspect_id, event)
                )

                if candidate and not improved_validate(
                    candidate,
                    question,
                    suspect_id,
                    discovered,
                ):

                    return candidate, True

    return safe_reply(suspect_id), False


class ImprovedPersonaPromptBuilder(
    KnowledgeBoundPersonaPromptBuilder
):

    def build(self, invocation):

        messages = super().build(invocation)

        payload = json.loads(
            messages[0]["content"]
        )

        category = question_type(
            invocation.user_message
        )

        instructions = [
            "시간을 물으면 해당 행동의 시각을 "
            "첫 문장에서 직접 답한다.",

            "업무 종료, 퇴실, 보고 전송은 "
            "서로 구별되는 행동이다.",

            "두 행동의 시각을 함께 답할 경우 "
            "각 행동을 별도 문장으로 설명한다.",

            "자신의 기존 진술과 객관적인 "
            "증거를 혼동하지 않는다.",

            "확인되지 않은 개인적인 관계나 "
            "목격 사실을 새롭게 만들어내지 않는다.",
        ]

        if category in {
            "pressure",
            "credibility",
            "accusation",
        }:

            instructions.extend([
                "단순히 이전 알리바이 문장을 "
                "반복하는 것은 충분한 답변이 아니다.",

                "왜 자신의 진술을 유지하는지, "
                "확인 가능한 근거 또는 확인의 "
                "한계를 질문에 맞게 설명한다.",
            ])

            strategies = {
                "yoon-seojin": (
                    "의심과 입증의 차이를 설명하고 "
                    "질문의 논리적 근거를 따진다."
                ),

                "park-minho": (
                    "자신이 실제 수행한 정비 작업과 "
                    "업무 범위를 중심으로 답한다."
                ),

                "choi-harin": (
                    "직접 확인한 부분과 "
                    "확인하지 못한 부분을 구분한다."
                ),
            }

            if invocation.agent_id in strategies:

                instructions.append(
                    strategies[invocation.agent_id]
                )

        if category == "relationship":

            instructions.append(
                "상대의 직책만 나열하지 말고 "
                "기존 설정에서 확인된 업무상 관계를 "
                "설명한다. 정보가 부족하면 인정한다."
            )

        payload["dialogue_quality_v2"] = {
            "question_type": category,
            "instructions": instructions,
            "invent_new_facts": False,
        }

        payload["rules"] = list(dict.fromkeys(
            payload.get("rules", [])
            + instructions
        ))

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages


class ImprovedPersonaTransport(
    ValidatedPersonaTransport
):

    def public_status(self):

        return {
            **super().public_status(),
            "validation_version": "v2",
            "grounded_alibi_fallback": True,
            "previous_reply_repeat_guard": True,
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

        previous = latest_assistant(invocation)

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
                output.usage_metadata or {}
            )

            issues = improved_validate(
                output.reply,
                question,
                suspect_id,
                discovered,
                output.finish_reason,
                previous,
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

                current_prompt = make_correction_prompt(
                    prompt,
                    issues,
                )

                payload = json.loads(
                    current_prompt[0]["content"]
                )

                payload[
                    "validation_correction"
                ]["requirements"].extend([
                    "현재 질문에 직접 답한다.",
                    "이전 답변을 그대로 반복하지 않는다.",
                    "각 행동과 시각을 별도 문장으로 설명한다.",
                ])

                current_prompt[0]["content"] = (
                    json.dumps(
                        payload,
                        ensure_ascii=False,
                    )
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
                else "persona-validation-fallback-v2"
            ),
            mode="rules",
            latency_ms=total_latency,
            usage_metadata=dict(total_usage),
        )
