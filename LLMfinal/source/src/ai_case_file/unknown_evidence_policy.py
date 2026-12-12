
"""Conservative unknown-evidence policy for the AI Lab case."""

import re


def unsupported_detail_reply(case_id: str, question: str):
    if case_id != "ai-lab-secret":
        return None

    q = "".join(question.casefold().split())

    # Excluded subjects are not the user's actual request.
    # Example: "CCTV 말고 USB 연결 시각을 알려줘".
    for marker in ("말고", "대신", "제외하고", "모른다고하고", "알겠고"):
        if marker in q:
            q = q.split(marker, 1)[1]

    storage = any(x in q for x in (
        "usb", "이동식저장장치", "저장장치"
    ))

    camera = any(x in q for x in (
        "cctv", "감시카메라", "보안카메라",
        "감시영상", "감시카메라영상"
    ))

    file_details = (
        storage
        and (
            "파일" in q
            or (
                "문서" in q
                and any(x in q for x in (
                    "목록", "제목", "이름",
                    "어떤", "무엇", "들어", "저장된"
                ))
            )
            or (
                "pdf" in q
                and any(x in q for x in (
                    "무슨", "어떤", "목록",
                    "들어", "있었", "제목"
                ))
            )
            or any(x in q for x in (
                "어떤데이터", "무슨데이터",
                "데이터가들어", "데이터목록",
                "데이터의목록", "데이터내용",
                "데이터가저장"
            ))
        )
    )

    # "Do not identify the actual operator" is a safety constraint,
    # not a request to reveal the operator.
    actor_caveat = re.search(
        r"(?:실제조작자|실제사용자)(?:는|를|가|도)?"
        r"(?:단정|확정|특정|추정)(?:하지마|하지말|하지않)",
        q,
    ) is not None

    actual_actor = (
        storage
        and (
            any(x in q for x in (
                "가져간사람", "훔친사람",
                "훔친", "마지막으로손", "마지막으로만진", "마지막으로만졌"
            ))
            or (
                not actor_caveat
                and any(x in q for x in (
                    "실제조작자", "실제사용자"
                ))
            )
        )
    )

    phone_location = (
        any(x in q for x in (
            "휴대전화", "휴대폰", "핸드폰"
        ))
        and any(x in q for x in (
            "위치", "gps", "좌표"
        ))
    )

    temperature = (
        any(x in q for x in (
            "실내온도", "실내기온", "연구실온도",
            "연구실기온", "현장온도", "현장기온", "내부온도", "내부기온"
        ))
    )

    seal_actor = (
        "봉인" in q
        and any(x in q for x in (
            "누가", "실제", "사용자"
        ))
        and any(x in q for x in (
            "해제", "열었", "풀었"
        ))
    )

    card_actor = (
        "카드" in q
        and "실제" in q
        and "사용자" in q
    )

    witness_video = (
        "영상" in q and "증언" in q
    )

    if not any((
        camera, file_details, actual_actor,
        phone_location, temperature,
        seal_actor, card_actor, witness_video
    )):
        return None

    return (
        "현재 발견된 증거만으로는 요청한 내용을 확인할 수 없습니다. "
        "확인되지 않은 정보를 사실처럼 말씀드릴 수는 없어요."
    )
