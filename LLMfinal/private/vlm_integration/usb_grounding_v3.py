from __future__ import annotations

import re


USB_SUBJECT = (
    r"(?:USB|AI-USB-17|저장장치)"
)

USB_ACTION = (
    r"(?:연결했|연결하였|연결됐다|"
    r"연결됐|연결되었|연결되었|"
    r"연결된|연결했다|연결합니다|"
    r"연결했어요|연결 시각|연결 시간)"
)

# Remove only known evidence-title expressions
# from the text used for claim detection.

TITLE_PATTERN = re.compile(
    r"(?:워크스테이션\s*)?USB\s*연결\s*기록",
    re.IGNORECASE,
)

HIDDEN_USB_DETAILS = re.compile(
    r"22\s*:\s*43(?::18)?|"
    r"22\s*시\s*43\s*분|"
    r"\bysj\b|"
    r"8\.2\s*(?:GB|기가)|"
    r"AI-USB-17",
    re.IGNORECASE,
)

NEGATIVE_LIMIT = re.compile(
    r"(?:확정|단정|확인|입증)"
    r".{0,12}(?:수\s*없|못)|"
    r"알\s*수\s*없|"
    r"확인되지\s*않",
)

READ_PATTERN = re.compile(
    r"읽기|읽은|읽었|읽어",
    re.IGNORECASE,
)

TRANSFER_PATTERN = re.compile(
    r"(?:반출|유출|전송)"
    r"(?:했|됐|되었|된|했다|했다는)",
    re.IGNORECASE,
)


def usb_issues(reply, discovered):

    issues = set()

    discovered = set(discovered)

    if "ev_usb_log" not in discovered:

        if HIDDEN_USB_DETAILS.search(reply):
            issues.add("undiscovered_usb_detail")

    clauses = re.split(
        r"(?<!\d)[.!?。]+|"
        r"[!?。\n;]+|"
        r"(?<=\d)\.(?!\d)",
        reply,
    )

    for clause in clauses:

        cleaned = TITLE_PATTERN.sub(
            "감사 로그",
            clause,
        )

        connection_claim = bool(
            re.search(
                USB_SUBJECT
                + r".{0,100}"
                + USB_ACTION,
                cleaned,
                re.IGNORECASE,
            )
            or re.search(
                r"(?:USB|저장장치)"
                r"\s*연결\s*(?:시각|시간)",
                cleaned,
                re.IGNORECASE,
            )
        )

        if connection_claim:

            if not NEGATIVE_LIMIT.search(cleaned):

                issues.add(
                    "usb_connection_overclaim"
                )

        if TRANSFER_PATTERN.search(cleaned):

            if (
                re.search(
                    r"8\.2\s*(?:GB|기가)|"
                    r"USB|데이터|저장장치",
                    cleaned,
                    re.IGNORECASE,
                )
                and not NEGATIVE_LIMIT.search(
                    cleaned
                )
            ):

                issues.add(
                    "usb_transfer_overclaim"
                )

    return sorted(issues)


def repair_usb_validation(
    original_issues,
    reply,
    discovered,
):

    retained = set(original_issues)

    retained.discard(
        "usb_connection_overclaim"
    )

    retained.update(
        usb_issues(
            reply,
            discovered,
        )
    )

    return sorted(retained)
