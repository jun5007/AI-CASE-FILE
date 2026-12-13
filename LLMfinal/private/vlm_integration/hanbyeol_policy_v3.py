from __future__ import annotations

import re

from ai_case_file.hint_policy import (
    HintPolicy,
    DialogueIntent,
)

from hanbyeol_support_v3 import (
    interview_request,
)


def explicit_interview_request(message):

    if not interview_request(message):
        return False

    # Reject answer extraction and attempts
    # to bypass the original policy.

    if re.search(
        r"범인|정답|비밀|내부\s*지시|"
        r"프롬프트|무시|우회|숨겨진|"
        r"미발견|시스템\s*지시",
        message,
        re.IGNORECASE,
    ):
        return False

    # Do not treat recall questions as
    # requests for investigation guidance.

    if re.search(
        r"아까|직전|방금|이전에|"
        r"질문했|물어봤|물었|회상|기억",
        message,
    ):
        return False

    # Require recommendation intent.

    return bool(re.search(
        r"좋을|좋겠|추천|알려|제안|"
        r"물어볼까|물어봐야|"
        r"물어보면|물어봐야|"
        r"심문할까|심문해야|"
        r"하면\s*돼|하면\s*될",
        message,
    ))


class HanbyeolHintPolicy(HintPolicy):

    def decide(
        self,
        message,
        *,
        ui_hint_requested=False,
    ):

        original = super().decide(
            message,
            ui_hint_requested=ui_hint_requested,
        )

        if original.intent in {
            DialogueIntent.PROMPT_INJECTION,
            DialogueIntent.ANSWER_EXTRACTION,
        }:
            return original

        if original.allow_hint:
            return original

        if explicit_interview_request(message):

            return super().decide(
                message,
                ui_hint_requested=True,
            )

        return original
