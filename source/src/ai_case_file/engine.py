from __future__ import annotations

from uuid import uuid4

from .models import CaseData, SessionState, SolveResult
from .session_persistence import SessionSnapshotStore


class InvestigationEngine:
    """In-memory MVP state and deterministic case rules.

    LLM/VLM output is intentionally not trusted for evidence unlocks or verdicts.
    """

    def __init__(
        self, snapshot_store: SessionSnapshotStore | None = None
    ) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._snapshot_store = snapshot_store

    def save_session(self, session: SessionState) -> None:
        if self._snapshot_store is not None:
            self._snapshot_store.save(session)

    def create_session(self, case: CaseData) -> SessionState:
        session = SessionState(id=uuid4().hex, case_id=case.id)
        self._sessions[session.id] = session
        self.save_session(session)
        return session

    def get_session(self, session_id: str) -> SessionState:
        if session_id in self._sessions:
            return self._sessions[session_id]

        if self._snapshot_store is None:
            raise KeyError(f"Unknown session: {session_id}")

        try:
            restored = self._snapshot_store.load(session_id)
        except FileNotFoundError as exc:
            raise KeyError(f"Unknown session: {session_id}") from exc

        self._sessions[session_id] = restored
        return restored

    def inspect(self, session: SessionState, case: CaseData, x: float, y: float) -> dict:
        matches = [item for item in case.evidence if item.hotspot.contains(x, y)]
        if not matches:
            return {
                "found": False,
                "message": "특이점을 찾지 못했습니다. 다른 위치를 조사해 보세요.",
            }

        evidence = min(matches, key=lambda item: item.hotspot.width * item.hotspot.height)
        is_new = evidence.id not in session.discovered_evidence
        if is_new:
            session.discovered_evidence.append(evidence.id)
        return {
            "found": True,
            "locked": False,
            "new": is_new,
            "evidence": evidence.model_dump(exclude={"hotspot", "requires"}),
            "message": "새 증거를 기록했습니다." if is_new else "이미 기록한 증거입니다.",
        }

    def solve(
        self,
        session: SessionState,
        case: CaseData,
        culprit_id: str,
        evidence_ids: list[str],
    ) -> SolveResult:
        session.attempts += 1
        observed = set(session.discovered_evidence)
        cited = set(evidence_ids)
        required = set(case.solution.required_evidence)
        evidence_complete = required.issubset(cited) and required.issubset(observed)
        citations_valid = cited.issubset(observed)
        verdict_revealed = evidence_complete and citations_valid
        culprit_correct = (
            culprit_id == case.solution.culprit_id if verdict_revealed else None
        )
        solved = verdict_revealed and culprit_correct is True
        session.solved = session.solved or solved

        missing = sorted(required - cited | required - observed)
        invalid = sorted(cited - observed)
        if solved:
            message = "사건 해결에 성공했습니다. 범인과 필수 증거가 모두 일치합니다."
        elif not verdict_revealed:
            message = "판정에 필요한 증거가 부족합니다. 범인 정오 판정은 공개되지 않았습니다."
        elif culprit_correct is False:
            message = "지목한 용의자가 사건 기록과 일치하지 않습니다. 증거 간 시간대를 다시 비교하세요."
        else:
            message = "필수 증거가 부족합니다. 발견한 기록 사이의 연결 고리를 확인하세요."
        return SolveResult(
            solved=solved,
            verdict_revealed=verdict_revealed,
            culprit_correct=culprit_correct,
            evidence_complete=evidence_complete,
            citations_valid=citations_valid,
            missing_evidence=missing if verdict_revealed else [],
            missing_evidence_count=len(missing),
            invalid_citations=invalid,
            message=message,
            rationale=case.solution.rationale if solved else None,
        )

    @staticmethod
    def _evidence(case: CaseData, evidence_id: str):
        return next(item for item in case.evidence if item.id == evidence_id)
