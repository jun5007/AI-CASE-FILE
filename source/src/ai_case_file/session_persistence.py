"""Private, atomic JSON snapshots for game sessions."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from .models import SessionState


class SessionSnapshotStore:
    """Store session snapshots without exposing a public import API."""

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        if self.directory.is_symlink():
            raise ValueError("Session directory cannot be a symlink")
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory.chmod(0o700)

    def _path(self, session_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", session_id):
            raise ValueError("Invalid session ID")
        return self.directory / f"{session_id}.json"

    def save(self, session: SessionState) -> None:
        destination = self._path(session.id)
        fd, temporary = tempfile.mkstemp(
            prefix=".session-",
            suffix=".tmp",
            dir=self.directory,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(session.model_dump_json(indent=2))
                stream.flush()
                os.fsync(stream.fileno())

            os.replace(temporary, destination)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def load(self, session_id: str) -> SessionState:
        path = self._path(session_id)
        session = SessionState.model_validate_json(
            path.read_text(encoding="utf-8")
        )
        if session.id != session_id:
            raise ValueError("Stored session ID mismatch")
        return session
