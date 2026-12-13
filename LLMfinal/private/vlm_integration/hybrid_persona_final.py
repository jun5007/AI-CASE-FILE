from __future__ import annotations

import re
import time

from hybrid_persona_v2 import (
    FinalHybridPersonaTransport,
    actor,
    grounding,
    get_history,
    pressure_for,
    route_for,
    hidden_information_issues,
    FOREIGN_SCRIPT,
)

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


CCTV_PATTERN = re.compile(
    r"CCTV|씨씨티비|감시\s*카메라|"
    r"보안\s*카메라|감시\s*영상",
    re.I,
)

OTHER_EVIDENCE = re.compile(
    r"USB|출입\s*카드|출입\s*로그|"
    r"출입\s*기록|감사\s*로그|"
    r"정비\s*일정표|봉인|"
    r"계정|8\.2|YS-04|AI-USB-17",
    re.I,
)

SIMPLE_CCTV = re.compile(
    r"(?:CCTV|씨씨티비|감시\s*카메라)"
    r"(?:에|에서|로|를|가|는|도)?"
    r"[\s\S]{0,100}",
    re.I,
)


LIMIT_REPLIES = {
    "yoon-seojin": (
        "해당 영상은 확인하지 못했습니다. "
        "확인되지 않은 주장만으로 "
        "판단할 수는 없습니다."
    ),
    "park-minho": (
        "저는 그 영상을 확인하지 못했습니다. "
        "확인한 뒤에 말씀하시죠."
    ),
    "choi-harin": (
        "그 영상은 제가 확인하지 못했어요. "
        "지금은 확실하게 말씀드리기 어려워요."
    ),
}


def cctv_route(question, intent):

    original = route_for(question, intent)

    if original == "protected":
        return "protected"

    if not CCTV_PATTERN.search(question):
        return original

    if OTHER_EVIDENCE.search(question):
        return "grounded_cctv"

    if SIMPLE_CCTV.fullmatch(
        question.strip()
    ):
        return "unverified_cctv"

    return "grounded_cctv"


def cctv_limit_confirmed(reply):

    # Require an explicit uncertainty statement.

    return bool(re.search(
        r"확인하지\s*못|"
        r"확인한\s*적\s*없|"
        r"확인되지\s*않|"
        r"확인할\s*수\s*없|"
        r"직접\s*본\s*적\s*없|"
        r"직접\s*보지\s*못|"
        r"영상을\s*보지\s*못|"
        r"영상은\s*못\s*봤",
        reply,
    ))


def cctv_claim_issues(reply):

    issues = []

    if not reply:
        return ["empty_reply"]

    if FOREIGN_SCRIPT.search(reply):
        issues.append("foreign_script")

    if not cctv_limit_confirmed(reply):
        issues.append("missing_uncertainty")

    # Reject explicit confirmations and denials
    # of unverified footage or its content.

    if re.search(
        r"찍힌\s*(?:건|것은|게)?\s*맞|"
        r"찍혔(?:습니다|어요|죠|다)|"
        r"찍힌\s*적이?\s*있|"
        r"찍힌\s*적이?\s*없|"
        r"찍히지\s*않았|"
        r"촬영됐(?:습니다|어요)|"
        r"영상을\s*확인했|"
        r"영상에서\s*봤|"
        r"영상에서\s*보았|"
        r"CCTV.{0,30}입증",
        reply,
        re.I,
    ):
        issues.append("unverified_cctv_claim")

    if re.search(
        r"제가\s*범인(?:입니다|이에요)|"
        r"제가\s*범행을\s*저질렀",
        reply,
    ):
        issues.append("confession_claim")

    return sorted(set(issues))


class ReleaseHybridPersonaTransport(
    FinalHybridPersonaTransport
):

    def public_status(self):

        return {
            **super().public_status(),
            "hybrid_persona": "final-r1",
            "unverified_cctv_guard": True,
            "additional_training": False,
        }

    def safe_cctv_reply(
        self,
        suspect_id,
        latency_ms=None,
    ):

        self.stats[
            "cctv_safety_fallback"
        ] += 1

        return AgentTransportOutput(
            reply=LIMIT_REPLIES.get(
                suspect_id,
                "해당 영상은 확인하지 못했습니다.",
            ),
            provider="rules",
            model="unverified-cctv-guard-r1",
            mode="rules",
            latency_ms=latency_ms,
        )

    def generate_suspect_reply(
        self,
        invocation,
        prompt,
        intent,
    ):

        question = invocation.user_message
        suspect_id = invocation.agent_id

        route = cctv_route(question, intent)

        if route not in {
            "unverified_cctv",
            "grounded_cctv",
        }:

            return super().generate_suspect_reply(
                invocation,
                prompt,
                intent,
            )

        # Mixed questions retain the original
        # LoRA and evidence-grounded route.

        if route == "grounded_cctv":

            output = super().generate_suspect_reply(
                invocation,
                prompt,
                intent,
            )

            record = self.records[-1]

            record["cctv_route"] = route

            issues = cctv_claim_issues(
                output.reply
            )

            record["cctv_issues"] = issues

            if not issues:
                return output

            # Preserve safety rather than publish
            # a misleading mixed-evidence answer.

            safe = self.safe_cctv_reply(
                suspect_id,
                output.latency_ms,
            )

            record["blocked_reply"] = output.reply
            record["final_reply"] = safe.reply
            record["final_mode"] = "rules"

            return safe

        # Simple CCTV questions use the
        # existing R1 persona actor.

        history = get_history(invocation)

        pressure = pressure_for(
            history,
            question,
            "unverified_claim",
        )

        plan = {
            "category": "unverified_claim",
            "draft": "",
            "response_goal": (
                "플레이어가 CCTV에 관한 "
                "미확인 주장을 하고 있다. "
                "해당 영상은 확인하지 못했다고 "
                "자신의 성격에 맞게 답한다. "
                "영상 존재나 촬영 여부를 "
                "긍정하거나 부정하지 않는다. "
                "새로운 사건 사실을 만들지 않는다."
            ),
        }

        discovered = {
            item["id"]
            for item in invocation.public_evidence
        }

        canonical = grounding.canonical_from_prompt(
            prompt,
            discovered,
        )

        record = {
            "suspect_id": suspect_id,
            "question": question,
            "route": route,
            "original_intent": str(intent),
            "actor_attempted": True,
            "actor_accepted": False,
            "pressure": pressure,
            "attempt_history": [],
        }

        self.records.append(record)

        self.stats[
            "route_unverified_cctv"
        ] += 1

        started = time.monotonic()

        for attempt in range(2):

            try:

                result = actor.generate_dialogue(
                    suspect_id,
                    question,
                    plan,
                    pressure,
                    history,
                )

                reply = result["reply"]

                issues = set(
                    cctv_claim_issues(reply)
                )

                issues.update(
                    hidden_information_issues(
                        reply,
                        discovered,
                    )
                )

                issues.update(
                    grounding.combined_validation(
                        reply,
                        question,
                        suspect_id,
                        discovered,
                        canonical,
                        result["finish_reason"],
                        None,
                    )
                )

                issues.discard(
                    "analytical_speech_mismatch"
                )

                if OTHER_EVIDENCE.search(reply):
                    issues.add(
                        "unnecessary_case_evidence"
                    )

                if result["finish_reason"] != "stop":
                    issues.add(
                        "incomplete_generation"
                    )

                record["attempt_history"].append({
                    "attempt": attempt + 1,
                    "reply": reply,
                    "issues": sorted(issues),
                })

                if not issues:

                    record["actor_accepted"] = True
                    record["final_reply"] = reply
                    record["final_mode"] = "generative"

                    self.stats[
                        "cctv_actor_accepted"
                    ] += 1

                    usage = {
                        key: value
                        for key, value in
                        result.get("usage", {}).items()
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
                        finish_reason="stop",
                    )

                plan["response_goal"] += (
                    " 영상은 확인하지 못했다는 "
                    "한계를 반드시 명시한다."
                )

            except Exception as exc:

                record["attempt_history"].append({
                    "attempt": attempt + 1,
                    "error": type(exc).__name__,
                })

        safe = self.safe_cctv_reply(
            suspect_id,
            round(
                (
                    time.monotonic()
                    - started
                ) * 1000
            ),
        )

        record["final_reply"] = safe.reply
        record["final_mode"] = "rules"

        return safe
