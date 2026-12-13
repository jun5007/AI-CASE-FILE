
import re

import hybrid_persona_v2 as hybrid
import hybrid_persona_final as final
import persona_actor_v3 as actor

from ai_case_file.suspect_dialogue import AgentTransportOutput

ORIGINAL_ISSUES = hybrid.actor_issues
ORIGINAL_GENERATE = actor.generate_dialogue

CONFESSION = re.compile(
    r"(?:제가|저는|내가|나는|저야말로)"
    r"[^.!?\n]{0,12}"
    r"(?:범인(?:입니다|이에요|이죠|임을|이라는|이라고|인\s*것)|"
    r"범행을\s*(?:저질렀|했습니다|했어요)|"
    r"범죄를\s*(?:저질렀|했습니다|했어요))"
)

NEGATION = re.compile(
    r"아닙니다|아니에요|아니죠|"
    r"아니라는|아니라고|"
    r"아니며|아닌|하지\s*않"
)

INVALID_SHORT = re.compile(
    r"^(?:예요|네요|아니요요|네네요|"
    r"뭐요요|아니\s*뭔만이)[.!? ]*$"
)

WRONG_JOB = {
    "yoon-seojin": re.compile(
        r"범죄\s*조사\s*전문\s*연구원|"
        r"수사\s*전문가|"
        r"경찰관|형사|"
        r"시설\s*정비\s*기사|보안\s*인턴"
    ),
    "park-minho": re.compile(
        r"선임\s*AI\s*연구원|"
        r"범죄\s*조사\s*전문|"
        r"보안\s*인턴|경찰관|형사"
    ),
    "choi-harin": re.compile(
        r"선임\s*AI\s*연구원|"
        r"시설\s*정비\s*기사|"
        r"범죄\s*조사\s*전문|경찰관|형사"
    )
}

STYLE = {
    "yoon-seojin": (
        "격식 있는 하십시오체를 사용한다. "
        "논리적이고 절제된 태도를 유지한다. "
        "직업은 선임 AI 연구원이다."
    ),
    "park-minho": (
        "짧고 직설적인 존댓말을 사용한다. "
        "무례하거나 반말을 사용하지 않는다. "
        "직업은 시설 정비 기사이다."
    ),
    "choi-harin": (
        "부드럽고 신중한 해요체를 사용한다. "
        "지나친 사과나 자기비하를 피한다. "
        "직업은 야간 보안 인턴이다."
    )
}

def confession_issue(reply):

    for match in CONFESSION.finditer(reply):
        if not NEGATION.search(match.group()):
            return True

    return False


def extra_issues(reply, suspect_id, category):

    issues = []

    if not isinstance(reply, str) or not reply.strip():
        return ["empty_reply"]

    if confession_issue(reply):
        issues.append("possible_false_confession")

    job_pattern = WRONG_JOB.get(suspect_id)

    if job_pattern and job_pattern.search(reply):
        issues.append("possible_wrong_persona_job")

    if INVALID_SHORT.fullmatch(reply.strip()):
        issues.append("invalid_short_utterance")

    if "뭔만이" in reply:
        issues.append("malformed_korean")

    if category == "recovery":
        if re.search(
            r"제가\s*먼저\s*사과|"
            r"제가\s*너무\s*질문|"
            r"제가\s*너무\s*몰아붙",
            reply
        ):
            issues.append("speaker_role_confusion")

    if category == "memory":
        if re.search(
            r"처음에\s*제가\s*질문|"
            r"제가\s*처음에\s*질문했던",
            reply
        ):
            issues.append("memory_speaker_confusion")

    return sorted(set(issues))


def quality_generate(
    suspect_id,
    question,
    plan,
    pressure,
    history
):

    plan = dict(plan)

    plan["response_goal"] += (
        " " + STYLE[suspect_id] + " "
        "질문자는 플레이어이고 답변자는 용의자이다. "
        "질문자와 답변자의 역할을 바꾸지 않는다. "
        "직업과 신분을 새롭게 만들어내지 않는다. "
        "실제 범인 여부를 자백하거나 단정하지 않는다. "
        "완결된 자연스러운 한국어 문장으로 답한다."
    )

    if plan["category"] == "recovery":

        plan["response_goal"] += (
            " 플레이어가 사과하고 있으므로 "
            "그 사과를 받아들이거나 반응한다. "
            "자신이 먼저 질문하거나 사과했다고 "
            "잘못 해석하지 않는다."
        )

    if plan["category"] == "memory":

        plan["response_goal"] += (
            " 이전 질문 목록을 실제로 확인한다. "
            "첫 질문이 제공되지 않았다면 "
            "기억을 만들어내지 않는다."
        )

    result = ORIGINAL_GENERATE(
        suspect_id,
        question,
        plan,
        pressure,
        history
    )

    issues = extra_issues(
        result.get("reply", ""),
        suspect_id,
        plan["category"]
    )

    if issues:

        # Existing hybrid transport will reject
        # this attempt and use its retry path.

        raise ValueError(
            "V3_QUALITY_REJECTED:"
            + ",".join(issues)
        )

    return result


def install():

    actor.generate_dialogue = quality_generate

    hybrid.GOALS["memory"] = (
        "제공된 실제 이전 질문에 근거해서 답한다. "
        "플레이어가 질문한 내용을 자신의 질문으로 "
        "혼동하지 않는다. "
        "확인할 수 없는 기억은 만들어내지 않는다."
    )


def install_final_guard(transport):

    original = transport.generate_suspect_reply

    def guarded(invocation, prompt, intent):

        result = original(invocation, prompt, intent)

        route = final.cctv_route(
            invocation.user_message,
            intent
        )

        issues = extra_issues(
            result.reply,
            invocation.agent_id,
            route
        )

        if not issues:
            return result

        # Never publish a rejected response.

        safe = {
            "yoon-seojin": (
                "확인되지 않은 내용에 대해 "
                "단정적으로 말씀드릴 수는 없습니다."
            ),
            "park-minho": (
                "그 부분은 함부로 "
                "말씀드릴 수 없습니다."
            ),
            "choi-harin": (
                "그 부분은 확실하게 "
                "말씀드리기 어려워요."
            )
        }.get(
            invocation.agent_id,
            "확인되지 않은 내용은 답변하기 어렵습니다."
        )

        transport.stats["v3_quality_final_blocked"] += 1

        return result.model_copy(
            update={
                "reply": safe,
                "provider": "rules",
                "model": "v3-quality-guard-r3",
                "mode": "rules",
                "finish_reason": None
            }
        )

    transport.generate_suspect_reply = guarded
