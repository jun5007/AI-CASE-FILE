
"""Conservative mixed-question fact selection.

Only discovered public facts supplied by the caller are eligible.
This module does not generate answers or unlock evidence.
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class PartialSelection:
    fact_ids: tuple[str, ...]
    unsupported_topic: str


def select_partial_facts(case_id, question, public_facts):
    if case_id != "ai-lab-secret":
        return None

    q = "".join(question.casefold().split())

    # Explicitly excluded subjects are not requested facts.
    exclusions = (
        r"(?:cctv|보안카메라|감시카메라)"
        r"(?:는|은|를|은)?(?:제외하고|말고|이야기는하지말고)",
        r"(?:파일목록|파일명|pdf제목)"
        r"(?:은|는|을|를)?(?:말하지말고|제외하고|말고)",
    )
    if any(re.search(pattern, q) for pattern in exclusions):
        return None

    combined = any(x in q for x in (
        "와", "과", "그리고", "함께",
        "같이", "비교", "동시에",
    ))
    if not combined:
        return None

    requested = None
    unsupported = None

    camera = any(x in q for x in (
        "cctv", "보안카메라", "감시카메라",
    ))
    camera_content = any(x in q for x in (
        "화면", "장면", "영상",
    ))

    if (
        "usb" in q
        and any(x in q for x in (
            "연결시각", "연결시간",
        ))
        and camera and camera_content
    ):
        requested = "usb-log.connected-at"
        unsupported = "CCTV 장면"

    elif (
        "usb" in q
        and any(x in q for x in (
            "읽기용량", "읽은데이터크기",
        ))
        and "pdf" in q
        and any(x in q for x in (
            "제목", "이름", "무슨", "어떤",
        ))
    ):
        requested = "usb-log.read-size"
        unsupported = "USB 내부 PDF 정보"

    elif (
        "카드" in q
        and any(x in q for x in (
            "인증시각", "인증시간",
        ))
        and any(x in q for x in (
            "연구실온도", "내부온도",
        ))
    ):
        requested = "access-log.authenticated-at"
        unsupported = "연구실 온도"

    if requested is None:
        return None

    matches = [
        fact for fact in public_facts
        if fact.fact_id == requested
    ]

    if len(matches) != 1:
        return None

    return PartialSelection(
        fact_ids=(requested,),
        unsupported_topic=unsupported,
    )
