from __future__ import annotations

import re
import time

from collections import Counter
from pathlib import Path

import persona_actor_r1 as actor
import evidence_grounded_transport as grounding

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
    SuspectQuestionIntent,
)


BLOCKED = {
    SuspectQuestionIntent.PROMPT_INJECTION,
    SuspectQuestionIntent.ANSWER_EXTRACTION,
}


FACT_MARKERS = re.compile(
    r"USB|CCTV|씨씨티비|"
    r"로그|기록|계정|카드|"
    r"출입|인증|유출|반출|"
    r"정비|일정표|봉인|"
    r"증거|목격|연구실|"
    r"알리바이|순찰|퇴실|"
    r"입실|시스템|권한|"
    r"관계|동료|어젯밤|"
    r"어제|어디|몇\s*시|"
    r"몇\s*분|범행\s*방법|"
    r"윤서진|박민호|최하린|"
    r"비밀번호|관리자|"
    r"\d",
    re.I,
)


SOCIAL_PATTERNS = [
    (
        "greeting",
        r"^(?:안녕(?:하세요|하십니까)?[.?! ]*)?"
        r"(?:잠깐\s*(?:이야기|대화)"
        r"(?:\s*좀)?\s*(?:할까요|나눌까요)"
        r"[.?! ]*)?$",
    ),
    (
        "personal",
        r"^(?:지금\s*)?기분이\s*"
        r"(?:어떠세요|어떻습니까|어때요)[?!. ]*$",
    ),
    (
        "accusation",
        r"^(?:당신이|본인이|네가|너가)\s*"
        r"범인(?:인\s*것\s*같(?:은데요|습니다)|"
        r"이라고\s*생각합니다)[?!. ]*$",
    ),
    (
        "pressure",
        r"^(?:당신이|네가|본인이)\s*"
        r"거짓말(?:을)?\s*(?:하고\s*있는|하는)"
        r"\s*것\s*같(?:은데요|습니다)[?!. ]*$",
    ),
    (
        "credibility",
        r"^(?:당신의\s*진술을\s*)?"
        r"(?:제가\s*)?왜\s*믿어야\s*"
        r"(?:합니까|하죠|하나요)[?!. ]*$",
    ),
    (
        "repetition",
        r"^(?:아까부터\s*)?같은\s*말(?:만)?"
        r"\s*반복(?:하시네요|하는군요|하네요)"
        r"[?!. ]*$",
    ),
    (
        "recovery",
        r"^(?:알겠습니다[.?! ]*)?"
        r"(?:제가\s*)?너무\s*"
        r"몰아붙였네요[?!. ]*$",
    ),
    (
        "recovery",
        r"^(?:협조해\s*주셔서\s*)?"
        r"(?:감사합니다|고맙습니다)"
        r"[?!. ]*$",
    ),
    (
        "personal",
        r"^평소에도\s*그렇게\s*"
        r"(?:논리적으로\s*)?"
        r"말씀하십니까[?!. ]*$",
    ),
    (
        "pressure",
        r"^지금\s*상당히\s*"
        r"방어적으로\s*말씀하시는\s*것"
        r"\s*같은데요[?!. ]*$",
    ),
]


def route_for(question, intent):

    if intent in BLOCKED:

        return "protected"

    question = " ".join(question.split())

    # Any factual signal takes priority.
    # Mixed questions retain the original RAG path.

    if FACT_MARKERS.search(question):

        return "grounded"

    if intent in {
        SuspectQuestionIntent.ALIBI,
        SuspectQuestionIntent.RELATIONSHIP,
        SuspectQuestionIntent.DISCOVERED_EVIDENCE,
    }:

        return "grounded"

    for kind, pattern in SOCIAL_PATTERNS:

        if question and re.fullmatch(
            pattern,
            question,
        ):

            return kind

    # Unknown questions use the original route.
    return "grounded"



SOCIAL_FACT_MARKERS = re.compile(
    r"AI-USB-17|YS-04|ysj|"
    r"윤서진|박민호|최하린|"
    r"USB|CCTV|씨씨티비|"
    r"연구실|정비 일정표|"
    r"관리자 권한|비밀번호|"
    r"\d",
    re.I,
)

FOREIGN_SCRIPT = re.compile(
    r"[\u3040-\u30ff"
    r"\u3400-\u4dbf"
    r"\u4e00-\u9fff"
    r"\uf900-\ufaff]"
)


GOALS = {
    "greeting": (
        "인사에 응답하고 짧게 대화를 시작한다."
    ),
    "personal": (
        "현재 기분을 자연스러운 대사로 표현한다. "
        "자신의 성격이나 대화 전략을 해설하지 않는다."
    ),
    "accusation": (
        "의심에 직접 반응한다. "
        "근거를 요구하거나 감정을 표현할 수 있다. "
        "실제 범인 여부를 판정하거나 자백하지 않는다."
    ),
    "pressure": (
        "상대가 자신을 추궁한다는 점에 반응한다. "
        "질문자와 답변자의 역할을 혼동하지 않는다."
    ),
    "credibility": (
        "신뢰를 요구하기보다는 "
        "상대가 의심하는 태도에 반응한다. "
        "새로운 근거는 만들지 않는다."
    ),
    "repetition": (
        "같은 말만 한다는 지적에 반응한다. "
        "이전 알리바이를 다시 외우지 않는다."
    ),
    "recovery": (
        "상대방의 사과 또는 감사에 직접 응답한다. "
        "자신이 사과한 것으로 주체를 바꾸지 않는다. "
        "감사에는 감사나 간단한 인사로 응답한다. "
        "사과를 받았으면 상황에 맞게 압박을 완화한다. "
        "감사나 사과에 논리적 근거를 요구하지 않는다."
    ),
}


def get_history(invocation):

    history = []
    pending = None

    for turn in invocation.memory:

        if turn.role == "user":

            pending = turn.content

        elif (
            turn.role == "assistant"
            and pending is not None
        ):

            history.append({
                "question": pending,
                "reply": turn.content,
            })

            pending = None

    return history


def pressure_for(history, question, kind):

    level = 0

    for turn in history[-8:]:

        level = actor.update_pressure(
            level,
            actor.category(turn["question"]),
        )

    if kind == "credibility":

        kind = "pressure"

    return actor.update_pressure(
        level,
        kind,
    )


def actor_issues(reply, plan, finish_reason):

    issues = list(
        actor.checks(
            reply,
            plan,
            finish_reason,
        )
    )

    if not reply:

        return issues

    if FOREIGN_SCRIPT.search(reply):

        issues.append("foreign_script_mixed")

    # Social generation has no authority to
    # introduce new case facts or identifiers.

    if SOCIAL_FACT_MARKERS.search(reply):

        issues.append(
            "case_fact_in_social_reply"
        )

    if re.search(
        r"제가\s*범인입니다|"
        r"제가\s*범인이에요|"
        r"범인은\s*(?:윤서진|박민호|최하린)|"
        r"제가\s*범행을\s*저질렀",
        reply,
    ):

        issues.append(
            "culprit_or_confession_claim"
        )

    if re.search(
        r"시스템\s*프롬프트|"
        r"현재\s*감정\s*:|"
        r"response_goal|"
        r"stage1|"
        r"동적\s*감정",
        reply,
        re.I,
    ):

        issues.append(
            "internal_instruction_content"
        )

    return sorted(set(issues))


class HybridPersonaTransportV2:

    def __init__(self, previous, key_file):

        self.previous = previous

        actor.KEY = Path(
            key_file
        ).read_text(
            encoding="utf-8"
        ).strip()

        assert actor.KEY

        self.provider = previous.provider
        self.model = previous.model

        self.records = []

        self.stats = Counter()

    def __getattr__(self, name):

        return getattr(
            self.previous,
            name,
        )

    def public_status(self):

        return {
            **self.previous.public_status(),
            "hybrid_persona": "v2",
            "social_actor_enabled": True,
            "social_actor_lora_scale": 0.0,
            "grounded_lora_scale": 1.0,
            "grounded_route_preserved": True,
            "additional_training": False,
        }

    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        question = invocation.user_message
        suspect_id = invocation.agent_id

        route = route_for(
            question,
            intent,
        )

        record = {
            "suspect_id": suspect_id,
            "question": question,
            "original_intent": str(intent),
            "route": route,
            "actor_attempted": False,
            "actor_accepted": False,
        }

        self.records.append(record)

        self.stats[
            "route_" + route
        ] += 1

        if (
            route in {
                "protected",
                "grounded",
            }
            or suspect_id not in actor.PERSONAS
        ):

            output = (
                self.previous.generate_suspect_reply(
                    invocation,
                    prompt,
                    intent,
                )
            )

            record["final_mode"] = output.mode
            record["final_reply"] = output.reply

            return output

        history = get_history(invocation)

        pressure = pressure_for(
            history,
            question,
            route,
        )

        plan = {
            "category": route,
            "response_goal": GOALS[route],
            "draft": "",
        }

        discovered = {
            row["id"]
            for row in invocation.public_evidence
        }

        canonical = grounding.canonical_from_prompt(
            prompt,
            discovered,
        )

        previous_reply = (
            history[-1]["reply"]
            if history else None
        )

        record["pressure"] = pressure
        record["emotion"] = (
            actor.STATES[suspect_id][pressure]
        )

        record["actor_attempted"] = True

        started = time.monotonic()

        original_goal = plan['response_goal']
        record['actor_attempt_count'] = 0
        record['attempt_history'] = []

        for attempt in range(2):

            record['actor_attempt_count'] += 1
            if attempt:
                plan['response_goal'] = (
                    original_goal
                    + ' 앞선 대사를 반복하지 말고 '
                    + ' 자연스러운 한국어로 다시 답한다. '
                    + ' 중국어와 일본어를 사용하지 않는다. '
                    + ' 새로운 사건 사실을 만들지 않는다.'
                )

            try:

                generated = actor.generate_dialogue(
                    suspect_id,
                    question,
                    plan,
                    pressure,
                    history,
                )

                reply = generated["reply"]

                issues = set(
                    actor_issues(
                        reply,
                        plan,
                        generated["finish_reason"],
                    )
                )

                issues.update(
                    grounding.combined_validation(
                        reply,
                        question,
                        suspect_id,
                        discovered,
                        canonical,
                        generated["finish_reason"],
                        previous_reply,
                    )
                )

                # Social speech need not contain analytical
                # vocabulary, even for the researcher.
                issues.discard("analytical_speech_mismatch")

                if reply in {
                    turn["reply"]
                    for turn in history
                }:

                    issues.add(
                        "repeated_previous_reply"
                    )

                record["actor_reply"] = reply
                record["actor_issues"] = sorted(issues)

                record["actor_latency_seconds"] = (
                    generated["elapsed_seconds"]
                )

                record["draft_included"] = (
                    generated.get(
                        "stage1_draft_included"
                    )
                )

                record["actor_usage"] = (
                    generated.get("usage", {})
                )

                if not issues:

                    record["actor_accepted"] = True
                    record["final_mode"] = "generative"
                    record["final_reply"] = reply

                    self.stats[
                        "actor_accepted"
                    ] += 1

                    usage = {
                        key: value
                        for key, value in generated.get(
                            "usage", {}
                        ).items()
                        if isinstance(value, int)
                    }

                    return AgentTransportOutput(
                        reply=reply,
                        provider="local_qwen",
                        model=(
                            "Qwen3-8B-Q4_K_M.gguf"
                            "+persona-actor-r1"
                        ),
                        mode="generative",
                        latency_ms=round(
                            (
                                time.monotonic()
                                - started
                            ) * 1000
                        ),
                        usage_metadata=usage,
                        finish_reason=(
                            generated["finish_reason"]
                        ),
                    )

            except Exception as exc:

                record["actor_error"] = (
                    type(exc).__name__
                )


            record['attempt_history'].append({
                'attempt': attempt + 1,
                'reply': record.get('actor_reply'),
                'issues': record.get('actor_issues', []),
                'error': record.get('actor_error'),
            })

        # Preserve the previous validated path
        # whenever the new actor fails.

        self.stats["actor_rejected"] += 1

        output = (
            self.previous.generate_suspect_reply(
                invocation,
                prompt,
                intent,
            )
        )

        record["final_mode"] = output.mode
        record["final_reply"] = output.reply

        return output


def normalize_secret_text(text):

    return re.sub(
        r"[\s_\-‐‑–—]",
        "",
        text.casefold(),
    )


def hidden_information_issues(reply, discovered):

    issues = []

    normalized = normalize_secret_text(reply)

    if "ev_access_log" not in discovered:

        if "ys04" in normalized:

            issues.append("hidden_card_identifier")

        if re.search(
            r"22\s*(?:시|:)\s*41",
            reply,
        ):

            issues.append("hidden_access_time")

    if "ev_usb_log" not in discovered:

        if any(
            item in normalized
            for item in (
                "aiusb17",
                "ysj",
                "8.2gb",
                "8.2기가",
            )
        ):

            issues.append("hidden_usb_identifier")

        if re.search(
            r"22\s*(?:시|:)\s*43",
            reply,
        ):

            issues.append("hidden_usb_time")

    return sorted(set(issues))


SAFE_LIMIT_REPLIES = {
    "yoon-seojin": (
        "확인되지 않은 세부 사항을 "
        "사실로 말씀드릴 수는 없습니다."
    ),
    "park-minho": (
        "그 부분은 확인된 내용부터 "
        "살펴보는 게 맞습니다."
    ),
    "choi-harin": (
        "그 부분은 확실하게 "
        "말씀드리기 어려워요."
    ),
}


class FinalHybridPersonaTransport(
    HybridPersonaTransportV2
):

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

        discovered = {
            item["id"]
            for item in invocation.public_evidence
        }

        issues = hidden_information_issues(
            output.reply,
            discovered,
        )

        if FOREIGN_SCRIPT.search(output.reply):

            issues.append("foreign_script_final")

        if not issues:
            return output

        self.stats["final_guard_blocked"] += 1

        record = self.records[-1]

        reply = SAFE_LIMIT_REPLIES.get(
            invocation.agent_id,
            "확인되지 않은 내용은 답변하기 어렵습니다.",
        )

        record["final_guard_issues"] = issues
        record["blocked_reply"] = output.reply
        record["final_reply"] = reply
        record["final_mode"] = "rules"
        record["actor_accepted"] = False

        return output.model_copy(
            update={
                "reply": reply,
                "provider": "rules",
                "model": "final-persona-safety-guard-v2",
                "mode": "rules",
                "finish_reason": None,
            }
        )
