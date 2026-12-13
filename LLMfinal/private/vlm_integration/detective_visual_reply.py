from ai_case_file.hint_policy import DialogueIntent
from enhanced_detective_v2 import (
    EnhancedDetectiveService,
    visual_question,
)
from final_roles_game_app import final


def select_visual_records(session, message):

    selected = final.visual_retriever.retrieve(
        session,
        message,
        top_k=2,
    )

    if "현장" in message and not any(
        term in message.casefold()
        for term in ("usb", "출입", "정비", "봉인")
    ):
        selected = [
            item for item in selected
            if item["scope"] == "scene"
        ]

    return selected


def format_visual_observations(records):

    lines = []

    for item in records:

        label = (
            "전체 현장"
            if item["scope"] == "scene"
            else "발견한 증거 이미지"
        )

        lines.append(
            f"[{label} · AI 미검증 관찰]\n"
            + item["text"]
        )

    return "\n\n".join(lines)


class VisualDetectiveService(EnhancedDetectiveService):

    def respond(self, **kwargs):

        session = kwargs["session"]
        message = kwargs["message"]

        decision = self.policy.decide(
            message,
            ui_hint_requested=kwargs.get(
                "ui_hint_requested", False
            ),
        )

        blocked = {
            DialogueIntent.PROMPT_INJECTION,
            DialogueIntent.ANSWER_EXTRACTION,
            DialogueIntent.AMBIGUOUS_HELP,
        }

        result = super().respond(**kwargs)

        if (
            not visual_question(message)
            or decision.allow_hint
            or decision.intent in blocked
        ):
            return result

        records = select_visual_records(
            session, message
        )

        if not records:
            return result

        # Keep raw VLM text separate from the canonical
        # answer and from the LLM conversation memory.

        diagnostics = dict(result.diagnostics)

        diagnostics["visual_observations"] = [
            {
                "record_id": item["record_id"],
                "evidence_id": item["evidence_id"],
                "scope": item["scope"],
                "text": item["text"],
                "verification_status": "unverified",
                "verified_evidence": False,
                "can_unlock_evidence": False,
                "can_affect_verdict": False,
            }
            for item in records
        ]

        diagnostics["visual_observation_count"] = len(records)
        diagnostics["visual_source"] = "saved_vlm_observation"
        diagnostics["visual_authority"] = "unverified"
        diagnostics["visual_generated_by_detective"] = False

        return result.model_copy(
            update={
                "speculation": (
                    format_visual_observations(records)
                    + "\n\n위 내용은 AI의 이미지 관찰이며 "
                    "확정된 사건 사실이 아니에요."
                ),
                "diagnostics": diagnostics,
            }
        )
