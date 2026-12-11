from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Callable, Literal, TypeVar


DemoAction = Literal[
    "suspect_initial",
    "suspect_followup",
    "vision_card_reader",
    "detective_public_fact",
]

DEMO_HTTP_HARD_CAP = 4
DEMO_ACTION_AGENTS: dict[DemoAction, str] = {
    "suspect_initial": "yoon-seojin",
    "suspect_followup": "yoon-seojin",
    "vision_card_reader": "vision-observer",
    "detective_public_fact": "detective-hanbyeol",
}


class IntegratedDemoPolicyError(RuntimeError):
    """A sanitized policy failure for the opt-in integrated demo runner."""


@dataclass(frozen=True)
class DemoTicket:
    sequence: int
    session_id: str
    action: DemoAction
    agent_id: str
    idempotency_key: str


@dataclass
class DemoRecord:
    sequence: int
    action: DemoAction
    agent_id: str
    idempotency_key: str
    status: Literal["IN_FLIGHT", "SUCCESS", "FAILED"] = "IN_FLIGHT"
    diagnostics: dict[str, object] = field(default_factory=dict)


T = TypeVar("T")


class IntegratedDemoGuard:
    """Server-side, process-scoped guard for a separately approved demo.

    The guard is deliberately not connected to a public endpoint or URL flag.
    A future PART B runner must construct it explicitly for one session after
    approval.  It counts attempts before transport execution, rejects duplicate
    idempotency keys, and stops the remaining plan after any failed validation.
    """

    def __init__(
        self,
        *,
        session_id: str,
        enabled: bool = False,
        hard_cap: int = DEMO_HTTP_HARD_CAP,
    ) -> None:
        if hard_cap != DEMO_HTTP_HARD_CAP:
            raise ValueError("integrated demo hard cap must remain 4")
        if not session_id:
            raise ValueError("integrated demo requires a session ID")
        self.session_id = session_id
        self.enabled = enabled
        self.hard_cap = hard_cap
        self._records: list[DemoRecord] = []
        self._keys: set[str] = set()
        self._completed_actions: set[DemoAction] = set()
        self._stopped = False
        self._stop_reason: str | None = None
        self._lock = threading.Lock()

    def authorize(
        self,
        *,
        session_id: str,
        action: DemoAction,
        agent_id: str,
        idempotency_key: str,
    ) -> DemoTicket:
        with self._lock:
            if not self.enabled:
                raise IntegratedDemoPolicyError("integrated demo is not enabled")
            if self._stopped:
                raise IntegratedDemoPolicyError("integrated demo stopped after a failure")
            if session_id != self.session_id:
                raise IntegratedDemoPolicyError("session is not authorized for this demo")
            expected_agent = DEMO_ACTION_AGENTS.get(action)
            if expected_agent is None or agent_id != expected_agent:
                raise IntegratedDemoPolicyError("agent is not authorized for this demo action")
            if not idempotency_key or idempotency_key in self._keys:
                raise IntegratedDemoPolicyError("duplicate demo request was blocked")
            if action in self._completed_actions or any(
                item.action == action for item in self._records
            ):
                raise IntegratedDemoPolicyError("demo action was already attempted")
            if action == "suspect_followup" and "suspect_initial" not in self._completed_actions:
                raise IntegratedDemoPolicyError("suspect follow-up requires a successful first turn")
            if len(self._records) >= self.hard_cap:
                raise IntegratedDemoPolicyError("integrated demo HTTP hard cap was reached")
            record = DemoRecord(
                sequence=len(self._records) + 1,
                action=action,
                agent_id=agent_id,
                idempotency_key=idempotency_key,
            )
            self._keys.add(idempotency_key)
            self._records.append(record)
            return DemoTicket(
                sequence=record.sequence,
                session_id=session_id,
                action=action,
                agent_id=agent_id,
                idempotency_key=idempotency_key,
            )

    def complete(
        self,
        ticket: DemoTicket,
        *,
        success: bool,
        diagnostics: dict[str, object] | None = None,
    ) -> None:
        safe = self._sanitize_diagnostics(diagnostics or {})
        with self._lock:
            if ticket.session_id != self.session_id:
                raise IntegratedDemoPolicyError("demo ticket session mismatch")
            try:
                record = self._records[ticket.sequence - 1]
            except IndexError as exc:
                raise IntegratedDemoPolicyError("unknown demo ticket") from exc
            if (
                record.action != ticket.action
                or record.agent_id != ticket.agent_id
                or record.idempotency_key != ticket.idempotency_key
                or record.status != "IN_FLIGHT"
            ):
                raise IntegratedDemoPolicyError("invalid or completed demo ticket")
            record.diagnostics = safe
            record.status = "SUCCESS" if success else "FAILED"
            if success:
                self._completed_actions.add(record.action)
            else:
                self._stopped = True
                self._stop_reason = str(safe.get("error_category") or "validation_failed")

    def execute(
        self,
        *,
        session_id: str,
        action: DemoAction,
        agent_id: str,
        idempotency_key: str,
        operation: Callable[[], T],
        validate: Callable[[T], bool],
        diagnostics: Callable[[T], dict[str, object]],
    ) -> T:
        ticket = self.authorize(
            session_id=session_id,
            action=action,
            agent_id=agent_id,
            idempotency_key=idempotency_key,
        )
        try:
            result = operation()
            accepted = bool(validate(result))
            details = diagnostics(result)
        except Exception as exc:
            self.complete(
                ticket,
                success=False,
                diagnostics={"error_category": exc.__class__.__name__},
            )
            raise
        self.complete(ticket, success=accepted, diagnostics=details)
        if not accepted:
            raise IntegratedDemoPolicyError("demo response validation failed")
        return result

    def public_status(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "session_scoped": True,
                "hard_cap": self.hard_cap,
                "request_count": len(self._records),
                "automatic_retries": 0,
                "stopped": self._stopped,
                "stop_reason": self._stop_reason,
                "records": [
                    {
                        "sequence": item.sequence,
                        "action": item.action,
                        "agent_id": item.agent_id,
                        "status": item.status,
                        "diagnostics": dict(item.diagnostics),
                    }
                    for item in self._records
                ],
            }

    @staticmethod
    def _sanitize_diagnostics(values: dict[str, object]) -> dict[str, object]:
        allowed = {
            "provider",
            "model",
            "mode",
            "actual_http_request",
            "latency_ms",
            "token_usage",
            "json_valid",
            "security_valid",
            "response_adopted",
            "fallback",
            "semantic_review",
            "error_category",
        }
        safe = {key: values[key] for key in allowed if key in values}
        if "token_usage" in safe:
            raw_usage = safe["token_usage"]
            usage_fields = {
                "prompt_token_count",
                "candidates_token_count",
                "thoughts_token_count",
                "total_token_count",
            }
            safe["token_usage"] = (
                {
                    key: value
                    for key, value in raw_usage.items()
                    if key in usage_fields and isinstance(value, int)
                }
                if isinstance(raw_usage, dict)
                else {}
            )
        return safe
