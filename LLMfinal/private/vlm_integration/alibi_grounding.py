from __future__ import annotations

import re
from copy import deepcopy


ALIBI_RECORDS = {
    "yoon-seojin": [
        {
            "event": "departure",
            "time": "21:50",
            "approximate": True,
            "description": "연구실에서 나갔다는 기존 진술",
            "authority": "suspect_statement",
        },
    ],

    "park-minho": [
        {
            "event": "work_end",
            "time": "20:00",
            "approximate": False,
            "description": "정비 작업 종료 진술",
            "authority": "suspect_statement",
        },
        {
            "event": "departure",
            "time": "20:07",
            "approximate": False,
            "description": "퇴실 진술",
            "authority": "suspect_statement",
        },
        {
            "event": "report_sent",
            "time": "20:07",
            "approximate": False,
            "description": "작업 종료 보고 전송 진술",
            "authority": "suspect_statement",
        },
    ],

    "choi-harin": [
        {
            "event": "patrol_start",
            "time": "22:35",
            "approximate": False,
            "qualifier": "이후",
            "description": "반대편 건물 순찰 진술",
            "authority": "suspect_statement",
        },
        {
            "event": "patrol_tag",
            "time": "22:36",
            "approximate": False,
            "description": "순찰 태그 진술",
            "authority": "suspect_statement",
        },
        {
            "event": "patrol_tag",
            "time": "22:48",
            "approximate": False,
            "description": "순찰 태그 진술",
            "authority": "suspect_statement",
        },
    ],
}


EVENT_PATTERNS = {
    "departure": (
        r"퇴실|퇴장|나왔|나갔|나온|나간|떠났|떠난"
    ),
    "work_end": (
        r"작업.*(?:종료|끝|마쳤|마친)"
        r"|업무.*(?:종료|끝|마쳤|마친)"
    ),
    "report_sent": (
        r"보고.*(?:전송|보냈|제출|보낸)"
    ),
    "patrol_tag": r"태그",
    "patrol_start": (
        r"순찰.*(?:시작|언제|몇\s*시)"
    ),
}


def detect_event(question):
    for event, pattern in EVENT_PATTERNS.items():
        if re.search(pattern, question):
            return event

    return None


def records_for(suspect_id):
    return deepcopy(
        ALIBI_RECORDS.get(suspect_id, [])
    )


def select_alibi(suspect_id, question):
    event = detect_event(question)

    if event is None:
        return []

    return [
        row for row in records_for(suspect_id)
        if row["event"] == event
    ]


TIME_PATTERN = re.compile(
    r"(?:(오전|오후|밤|저녁|새벽)\s*)?"
    r"(?<!\d)(\d{1,2})"
    r"(?:\s*시\s*(?:(\d{1,2})\s*분)?"
    r"|:(\d{2})(?!\d))"
)


def extract_times(text):
    found = set()

    for match in TIME_PATTERN.finditer(text):
        period, hour, minute1, minute2 = (
            match.groups()
        )

        hour = int(hour)
        minute = int(minute1 or minute2 or 0)

        if period in {"오후", "밤", "저녁"}:
            if hour < 12:
                hour += 12

        elif period in {"오전", "새벽"}:
            if hour == 12:
                hour = 0

        if 0 <= hour < 24 and 0 <= minute < 60:
            found.add(f"{hour:02d}:{minute:02d}")

    return found


def is_direct_time_question(question):
    return bool(re.search(
        r"몇\s*시|언제|시각|시간",
        question,
    ))


def alibi_issues(suspect_id, question, reply):
    # Restrict automatic validation to explicit
    # questions asking for a single event's time.

    if not is_direct_time_question(question):
        return []

    if re.search(
        r"증거|기록과|모순|출입\s*기록|"
        r"다르|거짓말|카드|USB",
        question,
        re.IGNORECASE,
    ):
        return []

    selected = select_alibi(
        suspect_id,
        question,
    )

    if not selected:
        return []

    expected = {
        row["time"] for row in selected
    }

    actual = extract_times(reply)

    allowed = {
        row["time"]
        for row in records_for(suspect_id)
    }

    issues = []

    if not expected.issubset(actual):
        issues.append(
            "missing_required_alibi_time"
        )

    if actual - allowed:
        issues.append(
            "unsupported_alibi_time"
        )

    # A correct number assigned to a wrong event
    # must not pass merely because it is present.

    event = detect_event(question)

    if event:
        for clause in re.split(
            r"[.!?。;\n]+|,\s*",
            reply,
        ):
            clause_event = detect_event(clause)
            clause_times = extract_times(clause)

            if clause_event and clause_times:
                event_times = {
                    row["time"]
                    for row in records_for(suspect_id)
                    if row["event"] == clause_event
                }

                if event_times and (
                    clause_times - event_times
                ):
                    issues.append(
                        "event_time_mismatch"
                    )

    return sorted(set(issues))


def build_alibi_context(suspect_id, question):
    return {
        "authority": "suspect_statement_only",
        "verified_evidence": False,
        "own_statements": records_for(
            suspect_id
        ),
        "relevant_statements": select_alibi(
            suspect_id,
            question,
        ),
        "rules": [
            "이 정보는 자신의 기존 진술이며 객관적 증거가 아니다.",
            "업무 종료와 퇴실 시각은 서로 다른 사건이다.",
            "질문에 해당하는 행동과 시각을 정확히 연결한다.",
            "기존 진술을 임의로 변경하지 않는다.",
            "근사 시각은 정확한 확정 시각처럼 표현하지 않는다.",
            "발견된 증거와 기존 진술이 충돌하면 그 차이를 유지한다.",
        ],
    }
