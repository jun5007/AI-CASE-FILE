
from pathlib import Path

import qwen3_vl_transport_v3 as original_vlm
import qwen3_vl_transport as legacy_vlm
import qwen3_vl_transport_recovery_v1 as recovered_vlm
import scene_v4_transport as scene_vlm

from evidence_ocr_transport_v3 import EvidenceOCRTransport
from evidence_ocr_transport import EvidenceOCRTransport as LegacyEvidenceOCRTransport

from ai_case_file.detective_dialogue import (
    DetectiveDialogueService,
    DialogueIntent,
)

BASE = Path(
    original_vlm.__file__
).resolve().parent

SCENE_WORKER = BASE / 'qwen3_vl_worker_v4_headroom6000_wha6ygx6.py'
OBJECT_WORKER = BASE / 'qwen3_vl_worker_v3_headroom6000_mkyhg369.py'
OCR_WORKER = BASE / 'qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py'
RESIDENT_WORKER = BASE / 'qwen3_vl_resident_worker.py'

INSTALLED = False

MAPPING_STATS = {
    "mapping_checked": 0,
    "mapping_repaired": 0,
}

ORIGINAL_GROUNDING = (
    DetectiveDialogueService._apply_grounding
)

def normalize_evidence_mapping(
    output,
    invocation,
    decision,
    session,
    registry,
    public_facts,
):

    if (
        registry is None
        or output.mode != "generative"
    ):
        return output

    fact_route = (
        decision.intent in {
            DialogueIntent.CASE_FACT,
            DialogueIntent.ALIBI_QUESTION,
        }
        and bool(public_facts)
    )

    if not fact_route:
        return output

    # Unknown, duplicated or undiscovered facts
    # must continue to be rejected.

    selected = registry.validate_selection(
        output.fact_ids,
        session.discovered_evidence
    )

    if not selected:
        raise ValueError(
            "Missing selected facts"
        )

    allowed_fact_ids = {
        item.fact_id
        for item in public_facts
    }

    if not set(output.fact_ids).issubset(
        allowed_fact_ids
    ):
        raise ValueError(
            "Selected facts outside public context"
        )

    discovered = set(
        session.discovered_evidence
    )

    if not set(output.evidence_ids).issubset(
        discovered
    ):
        raise ValueError(
            "Response cited undiscovered evidence"
        )

    relevant = registry.relevant_evidence_ids(
        invocation.user_message,
        session.discovered_evidence
    )

    if any(
        item.evidence_id not in relevant
        for item in selected
    ):
        raise ValueError(
            "Selected facts unrelated to question"
        )

    if not set(output.evidence_ids).issubset(
        relevant
    ):
        raise ValueError(
            "Response cited unrelated evidence"
        )

    expected = registry.evidence_ids_for(
        selected
    )

    MAPPING_STATS["mapping_checked"] += 1

    if set(output.evidence_ids) == set(expected):
        return output

    diagnostics = dict(
        output.diagnostics
    )

    diagnostics.update({
        "evidence_mapping_repaired": True,
        "mapping_authority": "server_fact_registry",
        "original_evidence_count": len(
            output.evidence_ids
        ),
        "mapped_evidence_count": len(expected)
    })

    MAPPING_STATS["mapping_repaired"] += 1

    return output.model_copy(
        update={
            "evidence_ids": expected,
            "diagnostics": diagnostics
        }
    )

def recovered_grounding(
    cls,
    output,
    *,
    invocation,
    decision,
    session,
    registry,
    public_facts,
):

    normalized = normalize_evidence_mapping(
        output,
        invocation,
        decision,
        session,
        registry,
        public_facts
    )

    # Keep the complete original grounding validator.

    return ORIGINAL_GROUNDING(
        normalized,
        invocation=invocation,
        decision=decision,
        session=session,
        registry=registry,
        public_facts=public_facts
    )

def recovered_ocr_worker(
    self,
    image_bytes,
    mime_type
):

    return self.run_worker(
        image_bytes,
        mime_type,
        "evidence",
        worker_path=OCR_WORKER
    )

def install():

    global INSTALLED

    if INSTALLED:
        return

    assert all(
        path.is_file()
        for path in [
            SCENE_WORKER,
            OBJECT_WORKER,
            OCR_WORKER,
            RESIDENT_WORKER
        ]
    )

    # Process-local routing only.
    # Do not overwrite original worker files.

    scene_vlm.WORKER = SCENE_WORKER

    original_vlm.WORKER = OBJECT_WORKER

    original_vlm.Qwen3VLTransport.run_worker = (
        recovered_vlm.Qwen3VLTransport.run_worker
    )

    # The final app imports EvidenceOCRTransport from the legacy module.
    # Patch that original base class too, or its requests would keep launching
    # one-shot model processes outside the resident queue.
    legacy_vlm.Qwen3VLTransport.run_worker = (
        recovered_vlm.Qwen3VLTransport.run_worker
    )

    EvidenceOCRTransport.run_ocr_worker = (
        recovered_ocr_worker
    )
    LegacyEvidenceOCRTransport.run_ocr_worker = (
        recovered_ocr_worker
    )

    DetectiveDialogueService._apply_grounding = (
        classmethod(recovered_grounding)
    )

    INSTALLED = True
