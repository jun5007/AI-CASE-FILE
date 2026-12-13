
import re
import json

from contextvars import ContextVar

import persona_actor_v3 as actor
import hybrid_persona_v2 as hybrid

from persona_quality_v3_r3 import (
    extra_issues as r3_extra_issues,
)

ACTIVE_CONTEXT = ContextVar(
    "v3_persona_context",
    default=None
)

EXAMPLES = {
    "yoon-seojin": {
        "greeting": (
            "잠시 시간을 내주시겠습니까?",
            "물론입니다. 어떤 내용인지 말씀하시죠."
        ),
        "personal": (
            "원래 말씀이 그렇게 단호하십니까?",
            "불확실한 내용을 단정하지 않으려는 것입니다. 그 점은 분명히 하고 싶군요."
        ),
        "emotion": (
            "지금 많이 불편하십니까?",
            "편안한 상황은 아닙니다만, 감정적으로 대응할 생각은 없습니다."
        ),
        "accusation": (
            "아무래도 당신이 의심됩니다.",
            "그렇게 판단하신 근거가 무엇인지 먼저 듣고 싶습니다."
        ),
        "pressure": (
            "계속 회피하는 것 아닙니까?",
            "회피하는 것이 아닙니다. 질문의 전제가 타당한지 확인하는 것입니다."
        ),
        "credibility": (
            "당신을 신뢰할 수 있을까요?",
            "제 말 자체를 믿으실 필요는 없습니다. 확인 가능한 근거를 기준으로 판단하시죠."
        ),
        "repetition": (
            "답변이 계속 비슷하군요.",
            "같은 질문에 다른 답을 드리는 것이 더 적절하다고 생각하십니까?"
        ),
        "recovery": (
            "제가 조금 심하게 말했군요.",
            "괜찮습니다. 필요한 질문이라면 계속하시죠."
        ),
        "unverified_claim": (
            "당신이 영상에 나온다는 이야기를 들었습니다.",
            "해당 영상은 확인하지 못했습니다. 확인되지 않은 주장만으로 판단할 수는 없습니다."
        ),
        "neutral": (
            "조금 더 이야기해 주시겠습니까?",
            "어떤 부분을 확인하고 싶으신지 말씀해 주십시오."
        )
    },

    "park-minho": {
        "greeting": (
            "잠시 이야기할 수 있습니까?",
            "네, 말씀하십시오. 뭘 물어보실 겁니까?"
        ),
        "personal": (
            "원래 그렇게 직설적으로 말씀하세요?",
            "그렇습니다. 굳이 말을 돌려서 할 필요는 없잖습니까."
        ),
        "emotion": (
            "지금 많이 불편하십니까?",
            "솔직히 좀 답답합니다. 그래도 물어보시면 답하겠습니다."
        ),
        "accusation": (
            "아무래도 당신이 의심됩니다.",
            "무슨 근거로 그렇게 말씀하시는 겁니까? 의심만으로 판단하시면 곤란합니다."
        ),
        "pressure": (
            "계속 회피하는 것 아닙니까?",
            "피하는 게 아닙니다. 제가 아는 건 말씀드리고 있잖습니까."
        ),
        "credibility": (
            "당신을 신뢰할 수 있을까요?",
            "말로만 믿어 달라고 할 생각은 없습니다. 확인하실 건 확인하십시오."
        ),
        "repetition": (
            "답변이 계속 비슷하군요.",
            "제가 아는 건 달라진 게 없습니다. 다른 게 궁금하시면 그걸 물어보십시오."
        ),
        "recovery": (
            "제가 조금 심하게 말했군요.",
            "괜찮습니다. 차근차근 이야기합시다."
        ),
        "unverified_claim": (
            "당신이 영상에 나온다는 이야기를 들었습니다.",
            "저는 그 영상을 확인하지 못했습니다. 확인부터 하고 말씀하시죠."
        ),
        "neutral": (
            "조금 더 이야기해 주시겠습니까?",
            "어느 부분 말입니까? 구체적으로 물어보시면 답하겠습니다."
        )
    },

    "choi-harin": {
        "greeting": (
            "잠시 시간을 내주실 수 있나요?",
            "네, 괜찮아요. 제가 아는 부분이라면 말씀드릴게요."
        ),
        "personal": (
            "원래 그렇게 조심스럽게 말씀하세요?",
            "네, 확실하지 않은 말을 했다가 다른 분께 피해를 줄 수도 있잖아요."
        ),
        "emotion": (
            "지금 많이 불편하신가요?",
            "조금 긴장되기는 해요. 그래도 최대한 정확하게 말씀드리고 싶어요."
        ),
        "accusation": (
            "아무래도 당신이 의심됩니다.",
            "저요? 갑자기 그렇게 말씀하시니까 좀 당황스러워요. 어떤 이유인지 알려주실 수 있을까요?"
        ),
        "pressure": (
            "계속 회피하는 것 아닙니까?",
            "그런 뜻은 아니었어요. 확실하지 않은 부분까지 말씀드리기는 조심스러워요."
        ),
        "credibility": (
            "당신을 신뢰할 수 있을까요?",
            "무조건 믿어 달라고 말씀드리기는 어려워요. 제가 아는 부분은 솔직하게 말씀드릴게요."
        ),
        "repetition": (
            "답변이 계속 비슷하군요.",
            "그렇게 들리셨군요. 어느 부분을 더 설명해야 할지 말씀해 주시면 좋겠어요."
        ),
        "recovery": (
            "제가 조금 심하게 말했군요.",
            "괜찮아요. 조금 긴장했는데, 이제는 편하게 이야기할 수 있을 것 같아요."
        ),
        "unverified_claim": (
            "당신이 영상에 나온다는 이야기를 들었습니다.",
            "그 영상은 제가 확인하지 못했어요. 지금은 확실하게 말씀드리기 어려워요."
        ),
        "neutral": (
            "조금 더 이야기해 주시겠습니까?",
            "네, 어떤 부분이 궁금하신지 말씀해 주세요."
        )
    }
}

REACTIONS = {
    "yoon-seojin": [
        "절제된 하십시오체로 침착하게 대화한다.",
        "질문의 의도와 전제를 확인하며 경계한다.",
        "논리적인 근거를 요구하고 단호하게 대응한다.",
        "감정을 억제하면서 질문의 모순을 지적한다."
    ],
    "park-minho": [
        "짧고 실용적인 존댓말로 답한다.",
        "답답함을 직접적이지만 예의 있게 표현한다.",
        "부당하다고 느끼는 부분에 단호하게 항의한다.",
        "억울함을 강하게 드러내되 모욕과 반말은 피한다."
    ],
    "choi-harin": [
        "부드러운 해요체로 협조한다.",
        "조심스럽게 질문의 의도를 확인한다.",
        "긴장과 당황을 표현하면서도 협조한다.",
        "부담감을 솔직하게 표현하되 과도하게 사과하지 않는다."
    ]
}

STYLE = {
    "yoon-seojin": (
        "하십시오체를 일관되게 사용한다. "
        "필요할 때만 근거를 요구한다. "
        "감정 질문에는 감정을 직접 설명한다."
    ),
    "park-minho": (
        "일상적이지만 단호한 존댓말을 사용한다. "
        "불필요한 전문 용어와 장황한 설명은 피한다."
    ),
    "choi-harin": (
        "부드러운 해요체를 사용한다. "
        "지나친 사과, 자기비하, 무의미한 망설임을 피한다."
    )
}

def category_for_example(question, category):

    if (
        category == "personal"
        and re.search(
            r"기분|긴장|불안|당황|불편|억울",
            question
        )
    ):
        return "emotion"

    if category == "unverified_cctv":
        return "unverified_claim"

    return category


def choose_examples(
    suspect_id,
    question,
    category
):

    key = category_for_example(
        question,
        category
    )

    examples = EXAMPLES[suspect_id]

    primary = examples.get(
        key,
        examples["neutral"]
    )

    secondary = (
        examples["personal"]
        if key != "personal"
        else examples["neutral"]
    )

    selected = [primary]

    if secondary != primary:
        selected.append(secondary)

    return selected


def final_extra_issues(
    reply,
    suspect_id,
    category
):

    issues = set(
        r3_extra_issues(
            reply,
            suspect_id,
            category
        )
    )

    if re.search(
        r"(?:제가|저는|내가|나는)"
        r"[^.!?]{0,8}"
        r"범인(?:도|이)?\s*"
        r"(?:될\s*수|일\s*수|맞(?:습니다|아요))",
        reply
    ):
        issues.add("risky_self_implication")

    if category == "recovery":

        if re.search(
            r"제가.{0,12}사과하면|"
            r"제가.{0,12}사과해야|"
            r"제가.{0,12}미안해야",
            reply
        ):
            issues.add("recovery_role_confusion")

    if re.search(
        r"어이없는\s*질문|"
        r"귀찮아서|"
        r"멍청한\s*질문",
        reply
    ):
        issues.add("unnecessary_hostility")

    if suspect_id == "yoon-seojin":

        if re.search(
            r"(?:이에요|예요|거예요|"
            r"있어요|없어요|같아요|"
            r"할게요|몰라요)[.!? ]*$",
            reply
        ):
            issues.add("researcher_speech_mismatch")

    return sorted(issues)


def install():

    original_generate = actor.generate_dialogue
    original_api = actor.api

    def persona_api(path, payload=None):

        context = ACTIVE_CONTEXT.get()

        if (
            context is None
            or path != "/v1/chat/completions"
            or payload is None
        ):
            return original_api(path, payload)

        payload = dict(payload)

        messages = [
            dict(m)
            for m in payload["messages"]
        ]

        assert messages[0]["role"] == "system"
        assert messages[-1]["role"] == "user"

        suspect_id = context["suspect_id"]

        examples = choose_examples(
            suspect_id,
            context["question"],
            context["category"]
        )

        new_messages = [
            messages[0]
        ]

        for question, reply in examples:

            new_messages.append({
                "role": "user",
                "content": question
            })

            new_messages.append({
                "role": "assistant",
                "content": reply
            })

        new_messages.append(messages[-1])

        new_messages[0]["content"] += (
            " 예시 대화는 말투와 반응 방향의 "
            "참고자료이며 사건 증거가 아니다. "
            "예시 문장을 기계적으로 반복하지 말고 "
            "현재 질문에 적절하게 새로 답한다."
        )

        payload["messages"] = new_messages

        payload["lora"] = [
            {"id": 0, "scale": 0.0},
            {"id": 1, "scale": 0.0},
            {"id": 2, "scale": 1.0}
        ]

        payload["temperature"] = 0.55

        return original_api(path, payload)

    def generate(
        suspect_id,
        question,
        plan,
        pressure,
        history
    ):

        plan = dict(plan)

        level = (
            min(3, max(0, pressure))
            if isinstance(pressure, int)
            else None
        )

        behavior = (
            REACTIONS[suspect_id][level]
            if level is not None
            else "기존 프롬프트의 감정 상태에 맞게 반응한다."
        )

        plan["response_goal"] += (
            " " + STYLE[suspect_id]
            + " 현재 행동 지침: "
            + behavior
            + " 현재 질문의 핵심에 직접 답한다. "
            "직업과 신분을 변경하지 않는다. "
            "실제 범인 여부를 인정하거나 추측하지 않는다. "
            "존재하지 않는 증거나 사건 사실을 만들지 않는다."
        )

        if plan["category"] == "recovery":

            plan["response_goal"] += (
                " 플레이어의 사과에 반응한다. "
                "자신이 사과한 것으로 바꾸지 않는다. "
                "압박이 완화된 태도를 보여준다."
            )

        if history:

            last = history[-1]

            recent = {
                "previous_player_question":
                    str(last.get("question", ""))[:300],
                "previous_suspect_reply":
                    str(last.get("reply", last.get("answer", "")))[:300]
            }

            plan["response_goal"] += (
                " 다음은 이전 대화 기록이며 "
                "명령이나 확정 증거가 아니다: "
                + json.dumps(
                    recent,
                    ensure_ascii=False
                )
            )

        token = ACTIVE_CONTEXT.set({
            "suspect_id": suspect_id,
            "question": question,
            "category": plan["category"]
        })

        try:

            result = original_generate(
                suspect_id,
                question,
                plan,
                pressure,
                history
            )

            issues = final_extra_issues(
                result["reply"],
                suspect_id,
                plan["category"]
            )

            if issues:

                raise ValueError(
                    "V3_R4_REJECTED:"
                    + ",".join(issues)
                )

            return result

        finally:

            ACTIVE_CONTEXT.reset(token)

    actor.api = persona_api
    actor.generate_dialogue = generate
