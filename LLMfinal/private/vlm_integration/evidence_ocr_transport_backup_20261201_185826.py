import re
import inspect

from qwen3_vl_transport import Qwen3VLTransport
import qwen3_vl_transport as original_transport

from evidence_observation_validator import (
    validate_discovered_evidence,
)

from observation_validator import SUSPECT_NAMES


class EvidenceOCRTransport(Qwen3VLTransport):

    def __init__(self, game):
        self.game = game

    def run_ocr_worker(self, image_bytes, mime_type):
        # Reuse the existing worker implementation
        # with an isolated module namespace.

        namespace = dict(vars(original_transport))

        namespace["WORKER"] = (
            original_transport.BASE
            / "qwen3_vl_worker_ocr_v2.py"
        )

        source = inspect.getsource(
            Qwen3VLTransport.run_worker
        )

        import textwrap

        exec(
            compile(
                textwrap.dedent(source),
                "<isolated_ocr_worker>",
                "exec",
            ),
            namespace,
        )

        return namespace["run_worker"](
            self,
            image_bytes,
            mime_type,
            "evidence",
        )

    def observe_image(
        self,
        *,
        image_bytes,
        mime_type,
        width,
        height,
        prompt,
        request_scope,
    ):

        if not isinstance(request_scope, str):
            raise ValueError("Invalid evidence scope")

        session_id, separator, evidence_id = (
            request_scope.partition(":")
        )

        if not separator:
            raise ValueError("Invalid evidence scope")

        if not re.fullmatch(
            r"[0-9a-f]{32}", session_id
        ):
            raise ValueError("Invalid session scope")

        session, case = self.game.session_and_case(
            session_id
        )

        evidence = next(
            (
                item for item in case.evidence
                if item.id == evidence_id
            ),
            None,
        )

        if evidence is None:
            raise ValueError("Unknown evidence")

        if evidence_id not in session.discovered_evidence:
            raise ValueError("Evidence not discovered")

        # Only record-style detail images use OCR-v2.
        if evidence_id in {
            "ev_access_log",
            "ev_usb_log",
        }:
            result = self.run_ocr_worker(
                image_bytes,
                mime_type,
            )
        else:
            result = self.run_worker(
                image_bytes,
                mime_type,
                "evidence",
            )

        validated = validate_discovered_evidence(
            result["raw"],
            evidence=evidence,
            discovered_evidence_ids=(
                session.discovered_evidence
            ),
        )

        if validated["status"] != "ACCEPTED_UNVERIFIED":
            raise ValueError(
                "VLM observation requires review"
            )

        # Preserve the original analyzer's stricter
        # person-name boundary. Exact names remain
        # available in the canonical evidence record.

        text = validated["observation"]
        redacted = False

        for name in SUSPECT_NAMES:
            if name in text:
                text = text.replace(
                    name, "[이름은 확정 기록 참조]"
                )
                redacted = True

        validated["observation"] = text

        result["validation"] = validated

        output = self.to_transport_output(result)

        output.diagnostics.update({
            "canonical_name_checked": True,
            "person_name_redacted": redacted,
            "rag_candidate": False,
            "verified_evidence": False,
            "can_unlock_evidence": False,
            "can_affect_verdict": False,
        })

        if redacted:
            output.limitations.append(
                "인명은 중복 노출 방지를 위해 "
                "서버 확정 기록에서 확인하세요."
            )

        return output
