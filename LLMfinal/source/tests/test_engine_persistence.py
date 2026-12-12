from ai_case_file.engine import InvestigationEngine
from ai_case_file.models import SessionState
from ai_case_file.session_persistence import SessionSnapshotStore


def test_engine_restores_saved_session(tmp_path):
    directory = tmp_path / "private_sessions"
    store = SessionSnapshotStore(directory)
    first = InvestigationEngine(snapshot_store=store)

    session = SessionState(
        id="d" * 32,
        case_id="ai-lab-secret",
    )
    session.discovered_evidence.append("ev_usb_log")
    session.agent_memories["detective-hanbyeol"] = [
        {"role": "user", "content": "증거를 확인하자"},
    ]

    first.save_session(session)

    restarted = InvestigationEngine(
        snapshot_store=SessionSnapshotStore(directory)
    )
    restored = restarted.get_session(session.id)

    assert restored.model_dump() == session.model_dump()


def test_default_engine_has_no_disk_restore(tmp_path):
    store = SessionSnapshotStore(tmp_path / "sessions")
    session = SessionState(
        id="e" * 32,
        case_id="ai-lab-secret",
    )
    store.save(session)

    engine = InvestigationEngine()

    try:
        engine.get_session(session.id)
    except KeyError:
        pass
    else:
        raise AssertionError("기본 엔진이 디스크 세션을 복원했습니다.")
