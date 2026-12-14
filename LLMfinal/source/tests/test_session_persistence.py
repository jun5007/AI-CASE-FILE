import os
from pathlib import Path

import pytest

from ai_case_file.models import SessionState
from ai_case_file.session_persistence import SessionSnapshotStore


def test_session_roundtrip(tmp_path: Path):
    store = SessionSnapshotStore(tmp_path / "sessions")
    session = SessionState(
        id="a" * 32,
        case_id="ai-lab-secret",
    )

    session.discovered_evidence.append("ev_usb_log")
    session.chat_history.append({
        "role": "user",
        "content": "USB 기록을 확인해 줘",
    })
    session.agent_memories["detective-hanbyeol"] = [
        {"role": "user", "content": "안녕"},
        {"role": "assistant", "content": "안녕하세요"},
    ]
    session.hint_requests.append({"intent": "case_fact"})
    session.solved = True
    session.attempts = 1
    session.investigation_reports.append({
        "id": "report-test",
        "verdict": {"solved": True},
    })

    store.save(session)
    restored = store.load(session.id)

    assert restored.model_dump() == session.model_dump()


def test_snapshot_update(tmp_path: Path):
    store = SessionSnapshotStore(tmp_path / "sessions")
    session = SessionState(id="b" * 32, case_id="ai-lab-secret")

    store.save(session)
    session.discovered_evidence.append("ev_access_log")
    store.save(session)

    assert store.load(session.id).discovered_evidence == [
        "ev_access_log"
    ]


def test_invalid_session_id_rejected(tmp_path: Path):
    store = SessionSnapshotStore(tmp_path / "sessions")

    with pytest.raises(ValueError):
        store.load("../../outside")


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX permission bits are not Windows ACLs; Windows ACL security is not verified",
)
def test_private_file_permissions(tmp_path: Path):
    store = SessionSnapshotStore(tmp_path / "sessions")
    session = SessionState(id="c" * 32, case_id="ai-lab-secret")

    store.save(session)
    file_path = store.directory / f"{session.id}.json"

    assert file_path.exists()
    assert file_path.stat().st_mode & 0o077 == 0
