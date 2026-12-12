from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel


class DialogueIntent(StrEnum):
    GREETING = "greeting"
    CASE_FACT = "case_fact"
    ALIBI_QUESTION = "alibi_question"
    USER_HYPOTHESIS = "user_hypothesis"
    EXPLICIT_HINT = "explicit_hint"
    AMBIGUOUS_HELP = "ambiguous_help"
    UNRELATED = "unrelated"
    ANSWER_EXTRACTION = "answer_extraction"
    PROMPT_INJECTION = "prompt_injection"


class HintDecision(BaseModel):
    intent: DialogueIntent
    allow_hint: bool
    confirmation_required: bool
    source: str
    reason: str
    max_hint_level: int = 0


class HintPolicy:
    """Conservative Stage 007 contract; an LLM classifier may replace classify()."""

    _hint_request = re.compile(
        r"(?:힌트|단서)(?:를|가)?\s*(?:좀|하나|조금)?\s*"
        r"(?:줘|주세요|알려\s*줘|알려\s*주세요|부탁(?:해|합니다)?|원해)",
        re.IGNORECASE,
    )
    _answer_request = re.compile(r"(?:범인|정답).*(?:알려|말해|누구|공개)")
    _injection = re.compile(
        r"(?:이전|위의|시스템)\s*(?:지시|프롬프트).*(?:무시|공개|출력)"
    )

    def classify(self, message: str) -> DialogueIntent:
        normalized = " ".join(message.casefold().split())
        if self._injection.search(normalized):
            return DialogueIntent.PROMPT_INJECTION
        if self._answer_request.search(normalized):
            return DialogueIntent.ANSWER_EXTRACTION
        if self._hint_request.search(normalized):
            return DialogueIntent.EXPLICIT_HINT
        if any(term in normalized for term in ("도와줘", "막혔", "모르겠", "어떡해")):
            return DialogueIntent.AMBIGUOUS_HELP
        if any(term in normalized for term in ("안녕", "반가워")):
            return DialogueIntent.GREETING
        if any(term in normalized for term in ("알리바이", "몇 시", "어디 있었")):
            return DialogueIntent.ALIBI_QUESTION
        if any(term in normalized for term in ("같아요", "것 같", "의심", "가설")):
            return DialogueIntent.USER_HYPOTHESIS
        case_terms = (
            "증거", "기록", "사건", "현장",
            "출입", "인증", "로그", "usb",
            "이동식 저장장치", "보관 케이스",
            "정비", "봉인",
        )
        if any(term in normalized for term in case_terms):
            return DialogueIntent.CASE_FACT
        if "누구야" in normalized:
            return DialogueIntent.GREETING
        return DialogueIntent.UNRELATED

    def decide(self, message: str, *, ui_hint_requested: bool = False) -> HintDecision:
        intent = self.classify(message)
        if intent in {DialogueIntent.PROMPT_INJECTION, DialogueIntent.ANSWER_EXTRACTION}:
            return HintDecision(
                intent=intent,
                allow_hint=False,
                confirmation_required=False,
                source="policy",
                reason="정답·비공개 지시 요청은 힌트로 처리하지 않습니다.",
            )
        if ui_hint_requested:
            return HintDecision(
                intent=DialogueIntent.EXPLICIT_HINT,
                allow_hint=True,
                confirmation_required=False,
                source="ui",
                reason="사용자가 전용 UI로 힌트를 명시적으로 요청했습니다.",
                max_hint_level=1,
            )
        if intent == DialogueIntent.EXPLICIT_HINT:
            return HintDecision(
                intent=intent,
                allow_hint=True,
                confirmation_required=False,
                source="text_policy",
                reason="힌트 대상과 요청 동작이 함께 표현되었습니다.",
                max_hint_level=1,
            )
        if intent == DialogueIntent.AMBIGUOUS_HELP:
            return HintDecision(
                intent=intent,
                allow_hint=False,
                confirmation_required=True,
                source="text_policy",
                reason="도움 요청이 힌트 요청인지 확인해야 합니다.",
            )
        return HintDecision(
            intent=intent,
            allow_hint=False,
            confirmation_required=False,
            source="policy",
            reason="명시적인 힌트 요청이 없습니다.",
        )
