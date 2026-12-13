from __future__ import annotations

import re

from observation_validator import (
    validate_observation,
)


FOREIGN_SCRIPT = re.compile(
    r"[\u3400-\u4dbf"
    r"\u4e00-\u9fff"
    r"\uf900-\ufaff"
    r"\u3040-\u30ff"
    r"\U00020000-\U000323af]"
)

KOREAN_SCRIPT = re.compile(
    r"[가-힣]"
)

UNSUPPORTED_INFERENCE = re.compile(
    r"범인|범행|용의자|"
    r"데이터\s*유출|"
    r"침입했|훔쳤|"
    r"고의로|조작했|"
    r"누군가|사용했던|"
    r"사용한\s*흔적",
    re.IGNORECASE,
)


def validate_scene_quality(data):

    original = validate_observation(
        data,
        expected_scope="scene",
    )

    if original["status"] != "ACCEPTED_UNVERIFIED":

        return {
            **original,
            "quality_version": "v4",
            "quality_filtered": False,
        }

    text = original["observation"]

    # Remove only line numbering and surrounding
    # whitespace, not the meaning of the observation.

    lines = [
        re.sub(
            r"^\s*(?:\d+[.)]|[-•])\s*",
            "",
            line,
        ).strip()
        for line in text.splitlines()
        if line.strip()
    ]

    candidates = []

    for line in lines:

        candidates.extend(
            sentence.strip()
            for sentence in re.split(
                r"(?<=[.!?])\s+",
                line,
            )
            if sentence.strip()
        )

    accepted = []
    rejected_reasons = []

    for sentence in candidates:

        if FOREIGN_SCRIPT.search(sentence):
            rejected_reasons.append(
                "MIXED_LANGUAGE"
            )
            continue

        if len(KOREAN_SCRIPT.findall(sentence)) < 8:
            rejected_reasons.append(
                "INSUFFICIENT_KOREAN"
            )
            continue

        if UNSUPPORTED_INFERENCE.search(sentence):
            rejected_reasons.append(
                "UNSUPPORTED_INFERENCE"
            )
            continue

        if not 10 <= len(sentence) <= 160:
            rejected_reasons.append(
                "INVALID_SENTENCE_LENGTH"
            )
            continue

        if not re.search(
            r"(?:습니다|입니다|있어요|보여요|"
            r"같아요|네요|보입니다)"
            r"[.!?]?$",
            sentence,
        ):
            rejected_reasons.append(
                "INCOMPLETE_SENTENCE"
            )
            continue

        if sentence not in accepted:
            accepted.append(sentence)

    accepted = accepted[:2]

    usable = bool(accepted)

    return {
        **original,
        "status": (
            "ACCEPTED_UNVERIFIED"
            if usable
            else "REVIEW_REQUIRED"
        ),
        "observation": "\n".join(accepted),
        "quality_version": "v4",
        "quality_filtered": (
            bool(rejected_reasons)
            or len(candidates) > 2
        ),
        "rejected_sentence_reasons": rejected_reasons,
        "accepted_sentence_count": len(accepted),
        "display_allowed": usable,
        "rag_candidate": False,
        "verified_evidence": False,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    }
