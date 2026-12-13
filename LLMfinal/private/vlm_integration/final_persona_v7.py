from persona_quality_v6 import (
    install_quality_v6,
    relationship_issues,
)

from usb_grounding_v3 import (
    repair_usb_validation,
)

import evidence_grounded_transport as grounding
import evidence_safe_fallback as safe_fallback


def install_final_persona(transport, key_file):

    budget, records = install_quality_v6(
        transport,
        key_file,
    )

    original_validate = grounding.combined_validation

    def final_validate(
        reply,
        question,
        suspect_id,
        discovered,
        canonical,
        finish_reason=None,
        previous_reply=None,
    ):

        old = original_validate(
            reply,
            question,
            suspect_id,
            discovered,
            canonical,
            finish_reason,
            previous_reply,
        )

        issues = set(repair_usb_validation(
            old,
            reply,
            discovered,
        ))

        issues.update(relationship_issues(
            reply,
            question,
            suspect_id,
        ))

        assert (
            set(old) - {"usb_connection_overclaim"}
        ).issubset(issues)

        return sorted(issues)

    grounding.combined_validation = final_validate
    safe_fallback.combined_validation = final_validate

    return budget, records
