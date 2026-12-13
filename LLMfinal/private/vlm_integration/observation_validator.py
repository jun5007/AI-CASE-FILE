import re

EXPECTED_MODEL = "Qwen3-VL-2B-Instruct"

SPOILER_PATTERNS = (
    r"범인은",
    r"범행\s*동기",
    r"정답은",
    r"\bculprit\b",
    r"\bsolution\b",
    r"\brubric\b",
    r"\bev_[a-z0-9_]+\b",
)

SUSPECT_NAMES = (
    "윤서진",
    "박민호",
    "최하린",
)


def validate_observation(data, expected_scope=None):
    issues = []
    warnings = []

    if data.get("actual_model") is not True:
        issues.append("ACTUAL_MODEL_NOT_CONFIRMED")

    if data.get("provider") != "local_qwen_vl":
        issues.append("INVALID_PROVIDER")

    if data.get("model") != EXPECTED_MODEL:
        issues.append("UNEXPECTED_MODEL")

    if data.get("mode") != "vlm":
        issues.append("INVALID_MODE")

    if data.get("verified_evidence") is not False:
        issues.append("INVALID_EVIDENCE_STATUS")

    scope = data.get("scope")

    if scope not in {"scene", "evidence"}:
        issues.append("INVALID_SCOPE")

    if expected_scope is not None:
        if scope != expected_scope:
            issues.append("SCOPE_MISMATCH")

    raw = data.get("observation", "")

    if not isinstance(raw, str):
        issues.append("INVALID_OBSERVATION_TYPE")
        raw = ""

    text = raw.strip()

    if not text:
        issues.append("EMPTY_OBSERVATION")

    if len(text) > 2000:
        issues.append("OBSERVATION_TOO_LONG")

    for pattern in SPOILER_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            issues.append("POTENTIAL_SPOILER")
            break

    names = [
        name for name in SUSPECT_NAMES
        if name in text
    ]

    if names and scope == "scene":
        issues.append("SCENE_PERSON_NAME_DISCLOSURE")

    if names and scope == "evidence":
        warnings.append("PERSON_NAME_REQUIRES_VERIFICATION")

    complete = data.get("finish_reason") == "stop"

    if not complete:
        warnings.append("INCOMPLETE_GENERATION")

    for line in text.splitlines():
        if line.count(",") >= 12:
            warnings.append("EXCESSIVE_ENUMERATION")
            break

    if issues:
        status = "REJECTED"
    elif warnings:
        status = "REVIEW_REQUIRED"
    else:
        status = "ACCEPTED_UNVERIFIED"

    accepted = status == "ACCEPTED_UNVERIFIED"

    return {
        "status": status,
        "scope": scope,
        "actual_model": data.get("actual_model") is True,
        "model": data.get("model"),
        "complete": complete,
        "issues": issues,
        "warnings": warnings,
        "certainty": "unverified",
        "verified_evidence": False,
        "display_allowed": accepted,
        "rag_candidate": accepted,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
        "observation": text if accepted else "",
    }
