from __future__ import annotations

import json
import re
from copy import deepcopy

from grounded_judge_v2 import report_texts


LIMIT_TOPICS = {
    "card_identity": {
        "subject": (
            r"카드\s*인증|출입\s*기록|"
            r"카드\s*사용|카드\s*기록"
        ),
        "object": (
            r"실제\s*(?:행동자|사용자|입실|"
            r"범행|신원|카드\s*사용자)|"
            r"직접적인\s*범행|"
            r"실제\s*조작자"
        ),
    },
    "usb_transfer": {
        "subject": (
            r"읽기\s*작업량|읽기\s*작업|"
            r"USB\s*활동량|USB\s*활동|"
            r"8\.2\s*GB"
        ),
        "object": (
            r"외부\s*(?:반출|유출)|"
            r"실제\s*반출량"
        ),
    },
}

CAUTION = re.compile(
    r"확정할\s*수\s*없|"
    r"단정할\s*수\s*없|"
    r"입증하지\s*(?:못|않)|"
    r"증명하지\s*(?:못|않)|"
    r"의미하지\s*않|"
    r"같은\s*의미가\s*아니|"
    r"알\s*수\s*없|"
    r"확인되지\s*않|"
    r"확정되지\s*않"
)

RECOMMENDATION = re.compile(
    r"명시|구분|설명|"
    r"주의|기술|"
    r"언급|밝히|"
    r"강조|보완|"
    r"작성|고려"
)

# Do not remove feedback about a distinct
# improvement merely because the same
# sentence mentions an addressed limitation.

OTHER_IMPROVEMENT = re.compile(
    r"대안|다른\s*용의자|"
    r"카드\s*오용|계정\s*도용|"
    r"시간\s*순서|"
    r"구체적인\s*근거|"
    r"추가\s*증거|"
    r"증거\s*ID|"
    r"반대\s*가설|"
    r"범행\s*동기"
)


def split_sentences(text):

    return [
        part.strip()
        for part in re.split(
            r"(?<=[.!?])\s+|\n+",
            text,
        )
        if part.strip()
    ]


def matching_topics(text):

    return {
        topic
        for topic, patterns in LIMIT_TOPICS.items()
        if re.search(
            patterns["subject"],
            text,
            re.IGNORECASE,
        )
        and re.search(
            patterns["object"],
            text,
            re.IGNORECASE,
        )
    }


def addressed_limitations(texts):

    addressed = {}

    for text in texts:

        for sentence in split_sentences(text):

            if not CAUTION.search(sentence):
                continue

            for topic in matching_topics(sentence):

                addressed.setdefault(
                    topic,
                    sentence,
                )

    return addressed


def is_duplicate_feedback(
    text,
    addressed,
):

    topics = matching_topics(text)

    if not topics:
        return False

    if not topics.issubset(
        set(addressed)
    ):
        return False

    if not RECOMMENDATION.search(text):
        return False

    if OTHER_IMPROVEMENT.search(text):
        return False

    if not CAUTION.search(text):
        return False

    return True


def clean_feedback_text(
    text,
    addressed,
):

    retained = []
    removed = []

    for sentence in split_sentences(text):

        if is_duplicate_feedback(
            sentence,
            addressed,
        ):

            removed.append(sentence)

        else:

            retained.append(sentence)

    return " ".join(retained), removed


def clean_feedback_items(
    items,
    addressed,
):

    retained = []
    removed = []

    for item in items:

        if isinstance(item, str):

            text = item

        elif hasattr(item, "feedback"):

            text = item.feedback

        else:

            retained.append(item)
            continue

        cleaned, deleted = clean_feedback_text(
            text,
            addressed,
        )

        removed.extend(deleted)

        if not cleaned:
            continue

        if isinstance(item, str):

            retained.append(cleaned)

        else:

            retained.append(
                item.model_copy(
                    update={"feedback": cleaned}
                )
            )

    return retained, removed


class JudgeQualityTransport:

    def __init__(self, previous):

        self.previous = previous

        self.provider = previous.provider
        self.model = previous.model

        self.reviewed_calls = 0
        self.removed_feedback_count = 0

    def public_status(self):

        return {
            **self.previous.public_status(),
            "judge_quality_version": "v3",
            "reviewed_calls": self.reviewed_calls,
            "removed_feedback_count": (
                self.removed_feedback_count
            ),
        }

    def generate_judge_analysis(
        self,
        invocation,
        prompt,
    ):

        addressed = addressed_limitations(
            report_texts(invocation)
        )

        messages = deepcopy(prompt)

        system = json.loads(
            messages[0]["content"]
        )

        system["policy"].extend([
            "보고서에 이미 설명된 한계를 "
            "다시 명시하라고 요구하지 않는다.",
            "기존 설명이 부족하다면 "
            "구체적으로 부족한 부분만 지적한다.",
            "검토한 대안 가설을 "
            "검토하지 않았다고 주장하지 않는다.",
            "명확한 문제를 발견하지 못했다면 "
            "억지로 개선 요구를 생성하지 않는다.",
        ])

        system[
            "already_addressed_limitations"
        ] = addressed

        messages[0]["content"] = json.dumps(
            system,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        output = (
            self.previous
            .generate_judge_analysis(
                invocation,
                messages,
            )
        )

        return self.review_output(
            invocation,
            output,
        )

    def review_output(
        self,
        invocation,
        output,
    ):

        addressed = addressed_limitations(
            report_texts(invocation)
        )

        updates = {}
        removed = []

        # Check supported fields dynamically
        # without altering the Judge schema.

        fields = type(output).model_fields

        for field in (
            "improvements",
            "improvement_suggestions",
            "improvement_questions",
            "thinking_improvements",
            "thinking_guidance",
            "next_steps",
            "recommendations",
        ):

            if field not in fields:
                continue

            value = getattr(output, field)

            if isinstance(value, list):

                cleaned, deleted = (
                    clean_feedback_items(
                        value,
                        addressed,
                    )
                )

            elif isinstance(value, str):

                cleaned, deleted = (
                    clean_feedback_text(
                        value,
                        addressed,
                    )
                )

            else:
                continue

            if deleted:

                updates[field] = cleaned
                removed.extend(deleted)

        diagnostics = dict(
            output.diagnostics
        )

        diagnostics.update({
            "judge_quality_version": "v3",
            "addressed_limitations": sorted(
                addressed
            ),
            "removed_duplicate_feedback": len(
                removed
            ),
            "unscored": True,
        })

        updates["diagnostics"] = diagnostics

        self.reviewed_calls += 1

        self.removed_feedback_count += len(
            removed
        )

        return output.model_copy(
            update=updates
        )


def install_judge_quality(service):

    transport = JudgeQualityTransport(
        service.transport
    )

    service.transport = transport

    return transport
