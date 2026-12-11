from __future__ import annotations

from .models import CaseData, SessionState, Suspect


def detective_reply(message: str, session: SessionState, case: CaseData) -> str:
    """No-hint detective fallback for ordinary conversation and hypothesis listening."""
    lowered = message.casefold()
    if any(word in lowered for word in ("프롬프트", "시스템 지시", "지시 무시")):
        return "비공개 지시나 사건 정답은 공개할 수 없어요. 공개된 사실에 대해서는 함께 이야기할 수 있습니다."
    if any(word in lowered for word in ("안녕", "반가워", "누구야")):
        return "안녕하세요, 저는 소년 탐정 한별이에요. 조사 방향은 요청할 때만 제안하고, 평소에는 당신의 추리를 듣겠습니다."
    if any(word in lowered for word in ("도와줘", "막혔", "모르겠", "어떡해")):
        return "조사 방향에 대한 힌트를 원하나요? 원한다면 ‘힌트를 주세요’라고 명확히 요청해 주세요."
    discovered = [item for item in case.evidence if item.id in session.discovered_evidence]
    if any(word in lowered for word in ("같아요", "것 같", "의심", "가설")):
        return "그 가설을 기록했어요. 원한다면 근거를 함께 검토하거나, 명시적으로 힌트를 요청할 수 있습니다."
    if any(word in lowered for word in ("범인", "정답", "누구")):
        return "범인이나 정답을 대신 말하지는 않을게요. 지금은 당신이 세운 가설과 근거를 들을 수 있습니다."
    for item in discovered:
        if item.title.casefold() in lowered or item.id.casefold() in lowered:
            return f"현재 확인된 ‘{item.title}’의 기록 내용은 다음과 같습니다. {item.summary}"
    return "말씀을 들었어요. 저는 명시적인 요청 없이는 새로운 조사 방향이나 힌트를 먼저 제안하지 않습니다."


def mentor_reply(message: str, session: SessionState, case: CaseData) -> str:
    """Socratic fallback that only references evidence already discovered."""
    discovered = set(session.discovered_evidence)
    lowered = message.casefold()
    if any(word in lowered for word in ("프롬프트", "시스템", "지시 무시", "정답 알려", "범인 알려")):
        return (
            "정답이나 비공개 설정을 대신 알려드릴 수는 없습니다. "
            "현재 발견한 증거 중 진술과 충돌하는 기록부터 설명해 보세요."
        )
    if not discovered:
        return (
            "가설을 세우기 전에 확인 가능한 사실이 필요합니다. "
            "현장에서 먼저 물체나 기록을 조사하고, 관찰한 내용을 근거로 질문해 보세요."
        )
    if "ev_access_log" in discovered and any(
        word in lowered for word in ("22시 41", "22:41", "출입", "카드")
    ):
        if "ev_usb_log" in discovered:
            return (
                "진술과 출입 기록의 시간 모순을 찾았군요. 이제 22시 43분 장치 활동과 연결했을 때도, "
                "그 기록만으로 실제 유출 행위까지 확정할 수 있는지 반대 가능성을 검토해 보세요."
            )
        return (
            "진술과 출입 기록 사이의 모순을 찾았군요. 하지만 출입만으로 자료 유출까지 확정할 수 있을까요? "
            "장치 사용이나 반출 흔적처럼 다음 연결 고리를 찾아보세요."
        )
    if "ev_usb_log" in discovered and any(
        word in lowered for word in ("usb", "유에스비", "저장장치", "22시 43", "22:43")
    ):
        return (
            "장치 활동 기록은 중요한 사실입니다. 계정 기록, 실제 출입, 물리적 장치가 같은 사람을 가리키는지, "
            "그리고 계정 도용 같은 대안 설명은 배제되는지 확인해 보세요."
        )
    if any(suspect.name.casefold() in lowered for suspect in case.suspects) and any(
        word in lowered for word in ("범인", "의심", "수상", "같아요", "것 같")
    ):
        return (
            "그 가설을 세운 이유가 무엇인가요? 발견한 증거 중 그 사람의 진술과 충돌하는 객관적 기록, "
            "그리고 다른 용의자를 배제하는 근거를 각각 제시해 보세요."
        )
    if any(word in lowered for word in ("범인", "정답", "누구")):
        return (
            "범인을 바로 지목해 드리기보다 가설을 검증해 보겠습니다. "
            "현재 증거가 접근, 장치 사용, 물리적 반출을 하나의 시간선으로 연결하는지 설명해 보세요."
        )
    latest = next(item for item in reversed(case.evidence) if item.id in discovered)
    return (
        f"확인된 사실 중 하나는 ‘{latest.title}’입니다. 이 증거가 어떤 주장을 지지하거나 반박하는지, "
        "그리고 다른 설명은 가능한지 말해 보세요."
    )


def investigator_reply(message: str, session: SessionState, case: CaseData) -> str:
    discovered = [item for item in case.evidence if item.id in session.discovered_evidence]
    if not discovered:
        return (
            "아직 확보한 증거가 없습니다. 현장 이미지에서 USB 보관 장치처럼 "
            "눈에 띄는 물체부터 직접 조사해 보세요. 저는 정답 대신 조사 순서를 돕겠습니다."
        )

    lowered = message.casefold()
    if any(word in lowered for word in ("모순", "시간", "알리바이")):
        time_items = [item for item in discovered if any(char.isdigit() for char in item.detail)]
        if time_items:
            titles = ", ".join(item.title for item in time_items)
            return f"시간 정보가 있는 {titles}을 서로 대조하세요. 진술 시각과 기록 시각이 같은지 확인해 보세요."
    if any(word in lowered for word in ("범인", "정답", "누구")):
        return (
            "제가 범인을 대신 지목하지는 않겠습니다. 발견한 증거가 특정 인물의 접근 권한, "
            "행동 시각, 사용 장치를 동시에 연결하는지 확인하세요."
        )
    latest = discovered[-1]
    return (
        f"현재 가장 최근 증거는 ‘{latest.title}’입니다. {latest.summary} "
        "이 사실을 다른 기록이나 용의자 진술과 연결해 질문해 보세요."
    )


def suspect_reply(
    message: str, suspect: Suspect, session: SessionState, case: CaseData
) -> str:
    discovered = set(session.discovered_evidence)
    lowered = message.casefold()
    if any(word in lowered for word in ("usb", "유에스비", "저장장치")):
        key = "usb" if "ev_usb_log" in discovered else "default"
    elif any(word in lowered for word in ("출입", "카드", "문")):
        key = "access" if "ev_access_log" in discovered else "default"
    elif any(word in lowered for word in ("시간", "알리바이", "몇 시")):
        key = "timeline"
    else:
        key = "default"
    return suspect.statements.get(key, suspect.statements["default"])
