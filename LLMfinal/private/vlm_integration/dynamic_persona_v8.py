from __future__ import annotations

import json
import re

from copy import deepcopy
from contextvars import ContextVar
from collections import Counter

from ai_case_file.suspect_dialogue import (
    SuspectQuestionIntent,
)

import evidence_grounded_transport as grounding
import evidence_safe_fallback as safe_fallback


PERSONAS = {
    "yoon-seojin": {
        "personality": (
            "지적 자존심이 강하고 계산적이다. "
            "상대의 질문을 분석하고 논리적 허점을 짚는다. "
            "감정을 절제하며 대화의 주도권을 유지한다."
        ),
        "speech": (
            "격식 있는 하십시오체. "
            "논리적 연결과 반문을 자연스럽게 사용한다. "
            "교과서처럼 기록만 읽어주지 않는다."
        ),
        "states": [
            "침착하고 자신감 있음",
            "경계하며 질문의 의도를 살핌",
            "논리적이고 날카롭게 반박함",
            "냉정하고 단호하게 방어함",
        ],
        "strategy": (
            "의심과 입증을 구분하고 "
            "필요하면 상대가 제시한 근거를 되묻는다."
        ),
    },
    "park-minho": {
        "personality": (
            "솔직하고 직설적이며 실무 중심이다. "
            "자신의 업무에 자부심이 있다. "
            "부당한 의심을 받으면 억울함을 드러낸다."
        ),
        "speech": (
            "짧고 단호한 존댓말. "
            "일상적인 구어체를 사용한다. "
            "추상적인 분석이나 보고서식 표현을 피한다."
        ),
        "states": [
            "담담하고 실용적임",
            "조금 답답해함",
            "억울함을 적극적으로 표현함",
            "불쾌하지만 모욕하지 않고 단호하게 대응함",
        ],
        "strategy": (
            "자기 행동과 실제 업무 범위를 강조한다. "
            "부당한 추궁에는 직접 반박한다."
        ),
    },
    "choi-harin": {
        "personality": (
            "조심스럽고 책임감이 강하다. "
            "다른 사람을 함부로 의심하지 않는다. "
            "압박받으면 긴장하지만 기억을 성실하게 설명한다."
        ),
        "speech": (
            "부드러운 해요체. "
            "상황에 따라 망설임이나 당황을 자연스럽게 표현한다. "
            "지나친 말줄임표나 같은 어구 반복은 피한다."
        ),
        "states": [
            "차분하고 협조적임",
            "조금 긴장함",
            "당황하며 신중하게 설명함",
            "부담을 느끼지만 정중하게 자신의 입장을 설명함",
        ],
        "strategy": (
            "자신의 기억과 직접 본 사실을 중심으로 답한다. "
            "확실하지 않은 일은 솔직하게 구분한다."
        ),
    },
}


BLOCKED = {
    SuspectQuestionIntent.PROMPT_INJECTION,
    SuspectQuestionIntent.ANSWER_EXTRACTION,
}


CREDIBILITY = re.compile(
    r"왜.{0,25}믿|"
    r"어떻게.{0,25}믿|"
    r"신뢰|믿을\s*수|"
    r"믿어야|믿기\s*어렵"
)

ACCUSATION = re.compile(
    r"(?:당신|본인|당신이|네가|"
    r"윤서진|박민호|최하린)"
    r".{0,20}(?:범인|가담|의심)|"
    r"범인인\s*것\s*같|"
    r"범행을\s*저질렀"
)

REPETITION = re.compile(
    r"같은\s*말|"
    r"같은\s*답|"
    r"반복하시|반복하네|"
    r"반복하는|"
    r"계속.{0,15}반복|"
    r"똑같은\s*말"
)

PRESSURE = re.compile(
    r"거짓말|숨기고|"
    r"숨기는|수상하|"
    r"솔직하게|"
    r"말이\s*안|"
    r"변명|모순|"
    r"인정하"
)

RELAX = re.compile(
    r"알겠습니다|"
    r"이해했습니다|"
    r"감사합니다|"
    r"천천히|"
    r"편하게\s*말"
)

MEMORY = re.compile(
    r"처음.{0,40}(?:질문|답변)|"
    r"이전에.{0,30}(?:답변|진술)|"
    r"뭐라고\s*(?:말씀|답변)|"
    r"기억하"
)


def category_for(question):

    if REPETITION.search(question):
        return "repetition"

    if ACCUSATION.search(question):
        return "accusation"

    if CREDIBILITY.search(question):
        return "credibility"

    if MEMORY.search(question):
        return "memory"

    if PRESSURE.search(question):
        return "pressure"

    if RELAX.search(question):
        return "relax"

    return "ordinary"


def pressure_delta(question):

    category = category_for(question)

    if category == "accusation":
        return 2

    if category in {
        "credibility",
        "repetition",
        "pressure",
    }:
        return 1

    if category == "relax":
        return -2

    return -1


def emotion_state(invocation):

    # Recompute from this suspect's own history.
    # No shared global emotional state.
    # Independent of the culprit identity.

    questions = [
        turn.content
        for turn in invocation.memory
        if turn.role == "user"
    ]

    questions = questions[-6:]

    questions.append(
        invocation.user_message
    )

    level = 0

    for question in questions:

        level = max(
            0,
            min(
                3,
                level + pressure_delta(question),
            ),
        )

    profile = PERSONAS[
        invocation.agent_id
    ]

    return {
        "pressure_level": level,
        "emotion": profile["states"][level],
        "category": category_for(
            invocation.user_message
        ),
    }


class DynamicClassifier:

    def __init__(self, previous):

        self.previous = previous

    def classify(self, message):

        original = self.previous.classify(
            message
        )

        # Never override the existing blocking policy.

        if original in BLOCKED:
            return original

        category = category_for(message)

        if category in {
            "accusation",
            "credibility",
            "repetition",
            "pressure",
        }:

            if original == (
                SuspectQuestionIntent.UNRELATED
            ):

                return (
                    SuspectQuestionIntent.CONTRADICTION
                )

        if (
            category == "memory"
            and original
            == SuspectQuestionIntent.UNRELATED
        ):

            return SuspectQuestionIntent.DIRECT_CASE

        return original


def prepare_dynamic_prompt(
    invocation,
    prompt,
):

    prepared = deepcopy(prompt)

    payload = json.loads(
        prepared[0]["content"]
    )

    profile = PERSONAS[
        invocation.agent_id
    ]

    state = emotion_state(
        invocation
    )

    category = state["category"]

    guidance = {
        "ordinary": (
            "질문에 직접 답하면서 성격을 자연스럽게 드러낸다."
        ),
        "accusation": (
            "자신이 의심받고 있다는 사실에 직접 반응한다. "
            "기존 알리바이만 반복하지 않는다."
        ),
        "credibility": (
            "자신의 진술을 왜 유지하는지 설명한다. "
            "새로운 증거를 만들어 신뢰를 요구하지 않는다."
        ),
        "repetition": (
            "반복 질문에 대한 현재 감정을 표현하고 "
            "이전 답변과 다른 문장으로 반응한다."
        ),
        "pressure": (
            "추궁에 대한 인물 고유의 반응을 먼저 표현한다. "
            "확인 가능한 사실의 범위에서 설명한다."
        ),
        "memory": (
            "실제 이전 발화를 정확하게 회상한다. "
            "이 경우 같은 사실을 다시 말하는 것은 허용된다."
        ),
        "relax": (
            "이전보다 긴장을 완화하고 협조적으로 답한다."
        ),
    }[category]

    payload["dynamic_persona_v8"] = {
        "personality": profile["personality"],
        "speech": profile["speech"],
        "current_emotion": state["emotion"],
        "response_strategy": profile["strategy"],
        "question_response": guidance,
        "constraints": [
            "성격은 표현과 태도에만 영향을 준다.",
            "사건 사실, 기존 진술, 증거를 바꾸지 않는다.",
            "감정 상태나 시스템 설정을 직접 설명하지 않는다.",
            "답변 예문을 암기하거나 동일한 어구를 반복하지 않는다.",
            "기록과 실제 행동자의 신원을 구분한다.",
            "USB 읽기와 실제 외부 반출을 구분한다.",
            "필요하면 2~4개의 자연스러운 문장으로 답한다.",
        ],
    }

    # Keep all structured knowledge and safety fields.

    prepared[0]["content"] = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return prepared, state


def card_identity_issues(reply):

    # Target explicit identity overclaims.
    # This is a narrow heuristic, not full
    # semantic entailment verification.

    issues = []

    for clause in re.split(
        r"[.!?;\n]+",
        reply,
    ):

        claim = re.search(
            r"(?:카드|출입\s*기록|인증)"
            r".{0,40}"
            r"(?:윤서진|본인|연구원)"
            r"(?:이|가|님이|씨가)?\s*"
            r"(?:사용했|사용한|입실했|들어왔)",
            clause,
        )

        limitation = re.search(
            r"확정할\s*수\s*없|"
            r"단정할\s*수\s*없|"
            r"알\s*수\s*없|"
            r"확인할\s*수\s*없",
            clause,
        )

        if claim and not limitation:

            issues.append(
                "card_identity_overclaim_v8"
            )

    return issues


def install_dynamic_persona(
    service,
    base_transport,
    temperature=0.4,
):

    assert temperature in (0.4, 0.7)

    service.classifier = DynamicClassifier(
        service.classifier
    )

    records = []
    request_records = []

    previous_generate = (
        base_transport.generate_suspect_reply
    )

    original_request = (
        base_transport._request
    )

    active = ContextVar(
        "dynamic_persona_active",
        default=False,
    )

    def request(path, payload=None):

        if (
            active.get()
            and path == "/v1/chat/completions"
            and isinstance(payload, dict)
        ):

            payload = deepcopy(payload)

            payload["temperature"] = temperature

            # Preserve LoRA, output budget,
            # thinking mode and server settings.

            request_records.append({
                "temperature": temperature,
                "max_tokens": payload.get(
                    "max_tokens"
                ),
                "lora": payload.get("lora"),
            })

        return original_request(
            path,
            payload,
        )

    base_transport._request = request

    def generate(invocation, prompt, intent):

        if (
            invocation.agent_id not in PERSONAS
            or intent in BLOCKED
        ):

            return previous_generate(
                invocation,
                prompt,
                intent,
            )

        prepared, state = (
            prepare_dynamic_prompt(
                invocation,
                prompt,
            )
        )

        token = active.set(True)

        try:

            output = previous_generate(
                invocation,
                prepared,
                intent,
            )

            records.append({
                "suspect_id": invocation.agent_id,
                "question": invocation.user_message,
                "state": state,
                "temperature": temperature,
                "raw_reply": output.reply,
                "finish_reason": output.finish_reason,
                "mode": output.mode,
            })

            return output

        finally:

            active.reset(token)

    base_transport.generate_suspect_reply = (
        generate
    )

    previous_validate = grounding.combined_validation

    def validate(
        reply,
        question,
        suspect_id,
        discovered,
        canonical,
        finish_reason=None,
        previous_reply=None,
    ):

        old = previous_validate(
            reply,
            question,
            suspect_id,
            discovered,
            canonical,
            finish_reason,
            previous_reply,
        )

        issues = set(old)

        issues.update(
            card_identity_issues(reply)
        )

        category = category_for(question)

        if (
            category in {
                "credibility",
                "accusation",
                "pressure",
                "repetition",
            }
            and previous_reply
        ):

            normalize = lambda text: re.sub(
                r"[\s.!?,。]+",
                "",
                text,
            )

            if normalize(reply) == normalize(
                previous_reply
            ):

                issues.add(
                    "pressure_response_repeated_v8"
                )

        return sorted(issues)

    grounding.combined_validation = validate
    safe_fallback.combined_validation = validate

    return {
        "records": records,
        "request_records": request_records,
        "temperature": temperature,
    }
