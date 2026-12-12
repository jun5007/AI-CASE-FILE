import os
import re
import json
import fcntl
import hashlib
import tempfile

from datetime import datetime, timezone
from pathlib import Path


BASE = Path(__file__).resolve().parent


class InvestigationMemory:

    def __init__(self, directory):
        self.directory = Path(directory).resolve()

        if (
            self.directory == BASE
            or not self.directory.is_relative_to(BASE)
        ):
            raise ValueError("Invalid memory directory")

        self.directory.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

    def _path(self, session_id):
        if not re.fullmatch(
            r"[0-9a-f]{32}", session_id
        ):
            raise ValueError("Invalid session ID")

        return self.directory / (
            session_id + ".json"
        )

    def load(self, session):
        path = self._path(session.id)

        if not path.exists():
            return []

        payload = json.loads(
            path.read_text(encoding="utf-8")
        )

        if payload["session_id"] != session.id:
            raise ValueError("Session mismatch")

        if payload["case_id"] != session.case_id:
            raise ValueError("Case mismatch")

        return [
            item for item in payload["records"]
            if item["scope"] == "scene"
            or item["evidence_id"]
            in session.discovered_evidence
        ]

    def add(
        self,
        *,
        session,
        scope,
        visual,
        evidence_id=None,
    ):

        if scope not in {"scene", "evidence"}:
            raise ValueError("Invalid scope")

        if scope == "scene" and evidence_id is not None:
            raise ValueError("Invalid scene evidence")

        if scope == "evidence":
            if (
                not evidence_id
                or evidence_id
                not in session.discovered_evidence
            ):
                raise ValueError("Evidence not discovered")

        if visual.get("actual_model") is not True:
            raise ValueError("Actual model not confirmed")

        if visual.get("mode") != "vlm":
            raise ValueError("Invalid visual mode")

        if visual.get("provider") != "local_qwen_vl":
            raise ValueError("Invalid visual provider")

        if visual.get("model") != "Qwen3-VL-2B-Instruct":
            raise ValueError("Unexpected visual model")

        diagnostics = visual.get("diagnostics", {})

        if diagnostics.get(
            "validation_status"
        ) != "ACCEPTED_UNVERIFIED":
            raise ValueError("Observation not accepted")

        for key in [
            "verified_evidence",
            "can_unlock_evidence",
            "can_affect_verdict",
        ]:
            if diagnostics.get(key) is not False:
                raise ValueError("Evidence authority violation")

        if scope == "evidence":
            if visual.get(
                "validation_status"
            ) != "VALIDATED":
                raise ValueError(
                    "Evidence analyzer validation required"
                )

        observations = [
            item["object_description"].strip()
            for item in visual.get("observations", [])
            if isinstance(
                item.get("object_description"), str
            )
            and item["object_description"].strip()
        ]

        if not 1 <= len(observations) <= 6:
            raise ValueError("Invalid observation count")

        if any(len(item) > 300 for item in observations):
            raise ValueError("Observation too long")

        record = {
            "session_id": session.id,
            "case_id": session.case_id,
            "scope": scope,
            "evidence_id": evidence_id,
            "source_type": "vlm_observation",
            "provider": visual["provider"],
            "model": visual["model"],
            "observations": observations,
            "actual_model": True,
            "verification_status": "unverified",
            "verified_evidence": False,
            "can_unlock_evidence": False,
            "can_affect_verdict": False,

            # Enable only after separate RAG policy tests.
            "rag_candidate": False,
        }

        identity = json.dumps(
            record,
            ensure_ascii=False,
            sort_keys=True,
        )

        record["record_id"] = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        record["created_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        path = self._path(session.id)

        lock_path = path.with_suffix(".lock")

        with lock_path.open("a") as lock:

            fcntl.flock(
                lock.fileno(), fcntl.LOCK_EX
            )

            records = self.load(session)

            for previous in records:
                if (
                    previous["record_id"]
                    == record["record_id"]
                ):
                    return previous

            records.append(record)

            payload = {
                "session_id": session.id,
                "case_id": session.case_id,
                "records": records,
            }

            fd, temporary = tempfile.mkstemp(
                prefix=".memory-",
                suffix=".tmp",
                dir=self.directory,
            )

            try:
                with os.fdopen(
                    fd, "w", encoding="utf-8"
                ) as stream:

                    json.dump(
                        payload,
                        stream,
                        ensure_ascii=False,
                        indent=2,
                    )

                    stream.flush()
                    os.fsync(stream.fileno())

                os.replace(temporary, path)

            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)

            return record
