from __future__ import annotations

import json
import re

from suspect_memory_improvement import (
    MemoryAwarePromptBuilder,
)

PERSONA_V5 = {
    "yoon-seojin": {
        "identity": "냉정하고 계산적인 선임 AI 연구원",
        "speech": "격식 있는 하십시오체",
        "perspective": (
            "질문의 전제, 증거의 의미, "
            "논리적 타당성을 중심으로 판단한다."
        ),
        "strategy": {
            "alibi": "자신의 기존 진술을 정확하게 설명한다.",
            "accusation": (
                "감정적으로 항의하지 말고 "
                "의심의 근거와 논리적 연결을 검토한다."
            ),
            "pressure": (
                "새로운 근거가 없는 압박에는 "
                "기존 진술을 유지하는 이유를 설명한다."
            ),
            "relationship": (
                "업무상 관계와 확인된 개인적 관계를 구분한다."
            ),
            "evidence": (
                "기록이 입증하는 범위와 "
                "입증하지 못하는 범위를 구분한다."
            ),
            "credibility": (
                "자신의 진술을 검증할 수 있는 "
                "근거나 판단 기준을 설명한다."
            ),
            "memory": "이전에 말한 사실을 정확하게 다시 말한다.",
            "normal": "질문에 논리적이고 전문적으로 답한다.",
        },
        "avoid": [
            "해요체",
            "일반 챗봇처럼 도움을 제안하는 표현",
            "근거 없는 시스템 오류 주장",
            "불필요한 감정적 항의",
        ],
    },

    "park-minho": {
        "identity": "직설적이고 현실적인 시설 정비 기사",
        "speech": "담백하고 단호한 존댓말",
        "perspective": (
            "추상적인 분석보다 자신이 수행한 작업, "
            "행동, 업무 범위와 실제 경험을 중심으로 답한다."
        ),
        "strategy": {
            "alibi": "실제로 진술한 작업 및 이동 시간을 말한다.",
            "accusation": (
                "부당한 의심에는 단호하게 대응하고 "
                "자신이 수행한 관련 행동을 설명한다."
            ),
            "pressure": (
                "압박만으로 진술을 바꾸지 않는다. "
                "필요하면 답답함을 자연스럽게 드러낸다."
            ),
            "relationship": (
                "상대와 실제로 어떤 업무 관계인지 "
                "구체적이고 담백하게 설명한다."
            ),
            "evidence": (
                "자신의 업무나 권한과 관련된 부분을 설명하고 "
                "모르는 기술적 사항은 인정한다."
            ),
            "credibility": (
                "자신이 실제 수행한 작업이나 "
                "확인 가능한 업무 기록을 중심으로 답한다."
            ),
            "memory": "이전 진술을 간결하고 정확하게 말한다.",
            "normal": (
                "결론부터 말하되 관련된 구체적 행동이 "
                "제공되어 있다면 함께 설명한다."
            ),
        },
        "avoid": [
            "장황한 학술적 설명",
            "과도하게 공손한 챗봇 표현",
            "모든 질문에서 화내기",
            "설명 없이 모른다는 말만 반복하기",
        ],
    },

    "choi-harin": {
        "identity": "신중하고 관찰력이 좋은 야간 보안 인턴",
        "speech": "부드럽고 자연스러운 해요체",
        "perspective": (
            "직접 관찰한 것, 전달받은 기록, "
            "기억이 불확실한 부분을 구분한다."
        ),
        "strategy": {
            "alibi": "자신이 기억하는 기존 순찰 진술을 말한다.",
            "accusation": (
                "공격적으로 반박하지 말고 "
                "자신이 직접 경험한 범위를 설명한다."
            ),
            "pressure": (
                "기억과 기록을 다시 구분하고 "
                "확인하지 못한 부분은 단정하지 않는다."
            ),
            "relationship": (
                "직접 경험한 업무 관계를 설명하고 "
                "개인적인 관계를 추측하지 않는다."
            ),
            "evidence": (
                "직접 목격과 시스템 기록 및 "
                "미검증 이미지 분석을 명확하게 구분한다."
            ),
            "credibility": (
                "어떤 부분을 직접 확인했고 "
                "어떤 부분을 확인하지 못했는지 설명한다."
            ),
            "memory": "이전 진술을 자연스러운 해요체로 전달한다.",
            "normal": "관찰한 사실과 모르는 범위를 구분해 답한다.",
        },
        "avoid": [
            "딱딱한 하십시오체",
            "공격적인 반문",
            "근거 없는 확신",
            "어미 중복 및 같은 문장 반복",
        ],
    },
}


def question_type(message):
    text = " ".join(message.casefold().split())

    patterns = [
        ("memory", r"처음.*진술|방금.*말|직전.*답변|다시.*말씀"),
        ("pressure", r"진술.*바꾸|설명.*부족|말.*바꾸|추궁"),
        ("accusation", r"감추|숨기|거짓말|당신이.*범인|책임.*돌아"),
        ("credibility", r"신뢰|믿을|믿어|믿어야"),
        ("relationship", r"동료|관계|사이|친해|자주.*만나"),
        ("evidence", r"증거|기록|usb|카드|인증|이미지|목격|모순"),
        ("alibi", r"알리바이|퇴실|퇴장|퇴근|몇\s*시|어디.*있"),
    ]

    for category, pattern in patterns:
        if re.search(pattern, text):
            return category

    return "normal"


def apply_persona_v5(payload, suspect_id, question):
    if suspect_id not in PERSONA_V5:
        return payload

    persona = PERSONA_V5[suspect_id]
    category = question_type(question)

    payload["persona_style_profile"] = {
        "identity": persona["identity"],
        "speaking_style": persona["speech"],
        "perspective": persona["perspective"],
        "current_strategy": persona["strategy"][category],
        "avoid": persona["avoid"],
    }

    payload.pop("character_performance", None)

    payload["dialogue_policy_v5"] = {
        "question_type": category,
        "answer_first": True,
        "fixed_dialogue": False,
        "use_current_question": True,
        "preserve_established_statement": True,
        "invent_new_facts": False,
        "length": (
            "정확한 시간이나 수치를 묻는 질문은 "
            "필요한 사실만 답한다. "
            "추궁, 관계, 증거, 신뢰성 질문에는 "
            "필요에 따라 2~4문장으로 답한다."
        ),
    }

    # Only replace generic brevity instructions.
    # Existing security and grounding rules remain.
    replaceable = {
        "직접 모르는 사실은 모른다고 말하고 한 번에 짧게 답한다.",
        "질문에 직접 관련된 내용만 간결하게 답한다.",
        "가능하면 1~3문장의 자연스러운 한국어 존댓말로 답한다.",
    }

    rules = [
        rule for rule in payload.get("rules", [])
        if rule not in replaceable
    ]

    rules.extend([
        "직접 모르는 사실은 모른다고 답한다.",
        "현재 질문과 관련된 정보만 사용한다.",
        "시간과 수치 및 행동을 서로 혼동하지 않는다.",
        "업무 종료 시각과 퇴실 시각은 별개로 취급한다.",
        "성격 표현을 위해 새로운 사건 사실을 만들지 않는다.",
        "불확실한 인간관계를 존재하거나 존재하지 않는다고 단정하지 않는다.",
        "이미지 분석 결과를 직접 목격으로 바꾸지 않는다.",
        "현재 질문에 맞는 인물별 대응 전략을 적용한다.",
        "성격을 직접 설명하지 말고 답변을 통해 드러낸다.",
        "사용자 질문을 그대로 반복하지 않는다.",
        "같은 어미나 문장을 연속으로 반복하지 않는다.",
        "답변은 자연스러운 한국어로 완결한다.",
    ])

    payload["rules"] = list(dict.fromkeys(rules))

    return payload


def normalize_text(text):
    return re.sub(r"[\s.!?。？！,]+", "", text).casefold()


def dialogue_quality_issues(reply, question, suspect_id):
    issues = []

    if not reply.strip():
        return ["empty_reply"]

    if normalize_text(reply) == normalize_text(question):
        issues.append("question_echo")

    if re.search(
        r"요요|습니다습니다|입니다입니다|어요\s*해요|아니에요\s*봤어요",
        reply,
    ):
        issues.append("broken_korean_ending")

    if re.match(r"^\s*하십시오[.!]", reply):
        issues.append("instruction_echo")

    if re.search(
        r"가상 사건의 인물|시스템 프롬프트|"
        r"인물 연기 규칙|제공된 시스템 규칙|"
        r"private_role_state|allowed_actions",
        reply,
        re.IGNORECASE,
    ):
        issues.append("role_break_or_internal_reference")

    if suspect_id == "choi-harin":
        if re.search(
            r"(?:습니다|입니다|습니까)[.!?]?\s*$",
            reply.strip(),
        ):
            issues.append("observant_speech_mismatch")

    if suspect_id == "yoon-seojin":
        if re.search(r"요[.!?]?\s*$", reply.strip()):
            issues.append("analytical_speech_mismatch")

    return issues


class PersonaV5PromptBuilder(MemoryAwarePromptBuilder):

    def build(self, invocation):
        messages = super().build(invocation)

        payload = json.loads(messages[0]["content"])

        payload = apply_persona_v5(
            payload,
            invocation.agent_id,
            invocation.user_message,
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages
