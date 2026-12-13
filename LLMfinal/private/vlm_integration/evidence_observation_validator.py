from observation_validator import (
    validate_observation,
    SUSPECT_NAMES,
)


def validate_discovered_evidence(
    raw,
    *,
    evidence,
    discovered_evidence_ids,
):
    result = validate_observation(
        raw,
        expected_scope="evidence",
    )

    result["canonical_comparison"] = False

    # Only evidence already discovered by the player.
    if evidence.id not in discovered_evidence_ids:
        result["issues"].append(
            "EVIDENCE_NOT_DISCOVERED"
        )

    # Preserve all existing rejection rules.
    if result["issues"]:
        result.update({
            "status": "REJECTED",
            "display_allowed": False,
            "rag_candidate": False,
            "observation": "",
        })
        return result

    canonical = " ".join([
        evidence.title,
        evidence.summary,
        evidence.detail,
    ])

    observation = raw["observation"]

    observed_names = [
        name for name in SUSPECT_NAMES
        if name in observation
    ]

    unexpected_names = [
        name for name in observed_names
        if name not in canonical
    ]

    if unexpected_names:
        result["issues"].append(
            "UNSUPPORTED_PERSON_NAME"
        )

    elif observed_names:
        result["warnings"] = [
            warning
            for warning in result["warnings"]
            if warning !=
            "PERSON_NAME_REQUIRES_VERIFICATION"
        ]

    result["canonical_comparison"] = True

    if result["issues"]:
        status = "REJECTED"

    elif result["warnings"]:
        status = "REVIEW_REQUIRED"

    else:
        status = "ACCEPTED_UNVERIFIED"

    accepted = status == "ACCEPTED_UNVERIFIED"

    result.update({
        "status": status,
        "display_allowed": accepted,

        # RAG integration requires a separate policy.
        "rag_candidate": False,

        "observation": observation if accepted else "",
        "verified_evidence": False,
        "certainty": "unverified",
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
    })

    return result
