from __future__ import annotations

import json
import re
from copy import deepcopy

from evidence_grounding_v2 import (
    target_evidence,
)

from persona_v5 import (
    question_type,
    normalize_text,
)

from prompt_budget_v2 import (
    install_prompt_budget_v2,
)


NAMES = {
    "yoon-seojin": "윤서진",
    "park-minho": "박민호",
    "choi-harin": "최하린",
}

PRESSURE_GUIDANCE = {
    "yoon-seojin": (
        "의심의 논리적 근거에 직접 반응한다. "
        "기존 퇴실 진술만 반복하지 않는다."
    ),
    "park-minho": (
        "의심에 단호하게 반응하고 "
        "자신의 정비 업무와 권한 범위를 설명한다."
    ),
    "choi-harin": (
        "의심에 차분하게 반응하고 "
        "직접 경험한 순찰과 목격 범위를 설명한다. "
        "해요체를 사용한다."
    ),
}


def other_names(suspect_id):

    return [
        name
        for agent_id, name in NAMES.items()
        if agent_id != suspect_id
    ]


def asks_both_relationships(question):

    return (
        question_type(question) == "relationship"
        and bool(re.search(
            r"두\s*사람|두\s*명|나머지\s*둘|"
            r"다른\s*둘|둘\s*다",
            question,
        ))
    )


def prepare_prompt(invocation, messages):

    prepared = deepcopy(messages)

    payload = json.loads(
        prepared[0]["content"]
    )

    if invocation.case_id != "ai-lab-secret":
        return prepared

    suspect_id = invocation.agent_id
    question = invocation.user_message

    discovered = {
        row["id"]
        for row in invocation.public_evidence
    }

    targets = target_evidence(question)

    category = question_type(question)

    guidance = []

    # Use only already discovered evidence.
    if (
        "ev_usb_log" in targets
        and "ev_usb_log" in discovered
    ):

        guidance.append(
            "USB 감사 로그의 실제 사건은 "
            "22:43:18, AI-USB-17, ysj 계정, "
            "8.2GB 읽기 작업이다. "
            "답변에서는 기록 제목을 반복하지 말고 "
            "읽기 작업의 의미를 설명한다."
        )

    if (
        "ev_access_log" in targets
        and "ev_access_log" in discovered
    ):

        guidance.append(
            "출입 기록은 22:41:02, YS-04 카드의 "
            "인증 성공이다. 실제 입실은 확정하지 않는다."
        )

    if (
        len(targets & discovered) > 1
    ):

        guidance.append(
            "두 기록을 각각 설명하고 "
            "자신의 업무 관점에서 의미를 답한다."
        )

    if category == "relationship":

        allowed = other_names(suspect_id)

        guidance.append(
            "다른 용의자의 정확한 이름은 "
            + ", ".join(allowed)
            + "이다. 이름과 직업을 바꾸지 않는다."
        )

    if category in {
        "accusation",
        "pressure",
        "credibility",
    }:

        guidance.append(
            PRESSURE_GUIDANCE[suspect_id]
        )

    if category == "memory":

        guidance.append(
            "처음 질문을 회상할 때는 "
            "현재 남아 있는 최초 대화 내용을 확인한다. "
            "기록에 없는 과거 발화를 만들지 않는다."
        )

    if suspect_id == "choi-harin":

        guidance.append(
            "모든 문장은 자연스러운 해요체로 답한다."
        )

    # Reduce irrelevant evidence text in
    # the actual model input only.
    # Do not modify the case or discovery state.

    if targets:

        scoped = []

        for row in payload.get(
            "discovered_public_evidence", []
        ):

            if row.get("id") not in discovered:
                continue

            if row["id"] in targets:

                item = deepcopy(row)

                # Distinguish the display title
                # from the actual recorded action.

                if row["id"] == "ev_usb_log":

                    item["title"] = (
                        "워크스테이션 USB 감사 로그"
                    )

                    item["summary"] = (
                        "22:43:18, AI-USB-17, "
                        "ysj 계정, 8.2GB 읽기 작업."
                    )

                scoped.append(item)

            else:

                scoped.append({
                    "id": row["id"],
                    "title": row.get("title", ""),
                })

        payload[
            "discovered_public_evidence"
        ] = scoped

    payload["answer_focus_v6"] = guidance

    prepared[0]["content"] = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return prepared


def normalize_harin_style(reply):

    # Limited sentence-ending normalization.
    # Do not add or remove factual claims.

    endings = {
        "했습니다": "했어요",
        "있었습니다": "있었어요",
        "없었습니다": "없었어요",
        "있습니다": "있어요",
        "없습니다": "없어요",
        "모릅니다": "몰라요",
        "않았습니다": "않았어요",
        "못했습니다": "못했어요",
        "됩니다": "돼요",
        "같습니다": "같아요",
        "말씀드립니다": "말씀드려요",
    }

    result = reply

    for original in sorted(
        endings,
        key=len,
        reverse=True,
    ):

        result = re.sub(
            re.escape(original)
            + r"(?=[.!?。]|\s*$)",
            endings[original],
            result,
        )

    def copula(match):

        previous = match.group(1)

        final_consonant = (
            ord(previous) - 0xAC00
        ) % 28

        ending = (
            "이에요"
            if final_consonant
            else "예요"
        )

        return previous + ending

    result = re.sub(
        r"([가-힣])입니다(?=[.!?。]|\s*$)",
        copula,
        result,
    )

    return result


def relationship_issues(
    reply,
    question,
    suspect_id,
):

    if not asks_both_relationships(question):
        return []

    missing = [
        name
        for name in other_names(suspect_id)
        if name not in reply
    ]

    if missing:

        return [
            "missing_expected_relationship_name"
        ]

    return []


def install_quality_v6(
    transport,
    key_file,
):

    budget = install_prompt_budget_v2(
        transport,
        key_file,
    )

    records = []

    budgeted_generate = (
        transport.generate_suspect_reply
    )

    def improved_generate(
        invocation,
        prompt,
        intent,
    ):

        prepared = prepare_prompt(
            invocation,
            prompt,
        )

        output = budgeted_generate(
            invocation,
            prepared,
            intent,
        )

        original_reply = output.reply

        final_reply = original_reply

        if invocation.agent_id == "choi-harin":

            final_reply = normalize_harin_style(
                original_reply
            )

        records.append({
            "suspect_id": invocation.agent_id,
            "question": invocation.user_message,
            "raw_model_reply": original_reply,
            "style_processed_reply": final_reply,
            "style_changed": (
                final_reply != original_reply
            ),
            "finish_reason": output.finish_reason,
        })

        # Existing outer validation still runs
        # against the processed reply.

        return output.model_copy(
            update={"reply": final_reply}
        )

    transport.generate_suspect_reply = (
        improved_generate
    )

    return budget, records
