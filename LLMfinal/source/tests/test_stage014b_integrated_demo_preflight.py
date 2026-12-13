import asyncio

import httpx
import pytest

import ai_case_file.main as main_module
from ai_case_file.gemini_transport import GeminiHTTPResponse, UrllibGeminiHTTPTransport
from ai_case_file.integrated_demo import (
    DEMO_HTTP_HARD_CAP,
    IntegratedDemoGuard,
    IntegratedDemoPolicyError,
)


COORDINATES = [
    (0.10, 0.70),
    (0.50, 0.30),
    (0.91, 0.25),
    (0.82, 0.56),
    (0.88, 0.75),
]


@pytest.fixture(autouse=True)
def forbid_real_network(monkeypatch):
    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("Stage 014-B PART A must not call Gemini")

    monkeypatch.setattr(UrllibGeminiHTTPTransport, "post_json", fail_if_called)


class FakeHTTP:
    is_real_network = False

    def __init__(self):
        self.request_count = 0

    def post_json(self, **_kwargs):
        self.request_count += 1
        return GeminiHTTPResponse(
            status_code=200,
            body={
                "candidates": [{
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": "fake contract response"}]},
                }],
                "usageMetadata": {
                    "promptTokenCount": 10,
                    "candidatesTokenCount": 4,
                    "totalTokenCount": 14,
                },
            },
        )


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def create_session() -> str:
    response = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    assert response.status_code == 200
    return response.json()["session"]["id"]


def report_payload() -> dict:
    return {
        "culprit_id": "yoon-seojin",
        "evidence_ids": [
            "ev_usb_case",
            "ev_usb_log",
            "ev_access_log",
            "ev_maintenance_note",
            "ev_broken_seal",
        ],
        "reasoning": "출입 기록과 USB 기록, 봉인 상태를 함께 비교했습니다.",
        "contradiction_analysis": "퇴근 진술과 22시 41분 출입 기록이 충돌합니다.",
        "contradiction_links": [
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_access_log"},
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_usb_log"},
        ],
        "alternative_analysis": "다른 두 용의자의 접근 가능성과 기록도 비교했습니다.",
        "alternative_suspect_ids": ["park-minho", "choi-harin"],
    }


def fake_demo_call(guard, fake, *, session_id, action, agent_id, key):
    return guard.execute(
        session_id=session_id,
        action=action,
        agent_id=agent_id,
        idempotency_key=key,
        operation=lambda: fake.post_json(
            url="https://invalid.example.test",
            headers={},
            payload={},
            timeout_seconds=1,
        ),
        validate=lambda response: response.status_code == 200,
        diagnostics=lambda _response: {
            "provider": "fake",
            "model": "contract-test-v1",
            "mode": "mock",
            "actual_http_request": False,
            "latency_ms": 0,
            "token_usage": {"total_token_count": 14},
            "json_valid": True,
            "security_valid": True,
            "response_adopted": True,
            "fallback": False,
            "semantic_review": "NOT_RUN",
        },
    )


def test_network_free_four_action_demo_and_game_contract_remain_separate():
    health = request("GET", "/api/health").json()
    assert health["suspect_dialogue"]["provider"] == "rules"
    assert health["detective_dialogue"]["provider"] == "rules"
    assert health["independent_judge"]["mode"] == "disabled"
    assert health["vlm"]["mode"] == "metadata"

    session_id = create_session()
    for x, y in COORDINATES:
        inspected = request(
            "POST", f"/api/sessions/{session_id}/inspect", json={"x": x, "y": y}
        )
        assert inspected.status_code == 200
        assert inspected.json()["visual_analysis"]["mode"] == "metadata"

    crop = request("GET", f"/api/sessions/{session_id}/scene-crops/ev_access_log")
    assert crop.status_code == 200
    assert crop.headers["content-type"] == "image/png"
    assert crop.content.startswith(b"\x89PNG")

    guard = IntegratedDemoGuard(session_id=session_id, enabled=True)
    fake = FakeHTTP()
    plan = [
        ("suspect_initial", "yoon-seojin", "turn-1"),
        ("suspect_followup", "yoon-seojin", "turn-2"),
        ("vision_card_reader", "vision-observer", "vision-1"),
        ("detective_public_fact", "detective-hanbyeol", "detective-1"),
    ]
    for action, agent_id, key in plan:
        fake_demo_call(
            guard,
            fake,
            session_id=session_id,
            action=action,
            agent_id=agent_id,
            key=key,
        )
    status = guard.public_status()
    assert fake.request_count == DEMO_HTTP_HARD_CAP == 4
    assert status["request_count"] == 4
    assert all(item["status"] == "SUCCESS" for item in status["records"])
    assert all(item["diagnostics"]["actual_http_request"] is False for item in status["records"])
    assert all(item["diagnostics"]["semantic_review"] == "NOT_RUN" for item in status["records"])

    suspect = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={
            "target": "suspect",
            "suspect_id": "yoon-seojin",
            "message": "사건 당일 행적을 설명해 주세요.",
        },
    ).json()
    mentor = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={
            "target": "mentor",
            "message": "현재 발견한 증거 범위에서 힌트를 하나 알려 줘.",
            "hint_requested": True,
        },
    ).json()
    assert suspect["provider"] == suspect["mode"] == "rules"
    assert mentor["provider"] == mentor["mode"] == "rules"
    assert mentor["hint_authorized"] is True

    report = request(
        "POST", f"/api/sessions/{session_id}/report", json=report_payload()
    )
    assert report.status_code == 200
    result = report.json()
    assert result["evaluation"]["verified_score"] == 70
    assert result["evaluation"]["overall_score"] is None
    assert result["evaluation"]["categories"]["logical_reasoning"]["status"] == "NOT_EVALUATED"
    assert result["judge_analysis"]["mode"] == "disabled"
    assert len(result["truth_timeline"]["steps"]) == 7
    assert request(
        "POST", f"/api/sessions/{session_id}/report", json=report_payload()
    ).status_code == 409


def test_demo_is_disabled_by_default_and_cannot_be_activated_by_client_data():
    guard = IntegratedDemoGuard(session_id="session-a")
    with pytest.raises(IntegratedDemoPolicyError, match="not enabled"):
        guard.authorize(
            session_id="session-a",
            action="suspect_initial",
            agent_id="yoon-seojin",
            idempotency_key="request-1",
        )
    assert guard.public_status()["request_count"] == 0
    assert "integrated_demo" not in request("GET", "/api/health").json()


def test_wrong_session_agent_duplicate_and_followup_order_are_blocked():
    guard = IntegratedDemoGuard(session_id="session-a", enabled=True)
    with pytest.raises(IntegratedDemoPolicyError, match="session"):
        guard.authorize(
            session_id="session-b",
            action="suspect_initial",
            agent_id="yoon-seojin",
            idempotency_key="wrong-session",
        )
    with pytest.raises(IntegratedDemoPolicyError, match="agent"):
        guard.authorize(
            session_id="session-a",
            action="suspect_initial",
            agent_id="park-minho",
            idempotency_key="wrong-agent",
        )
    with pytest.raises(IntegratedDemoPolicyError, match="first turn"):
        guard.authorize(
            session_id="session-a",
            action="suspect_followup",
            agent_id="yoon-seojin",
            idempotency_key="followup-too-early",
        )
    ticket = guard.authorize(
        session_id="session-a",
        action="suspect_initial",
        agent_id="yoon-seojin",
        idempotency_key="request-1",
    )
    with pytest.raises(IntegratedDemoPolicyError, match="duplicate"):
        guard.authorize(
            session_id="session-a",
            action="vision_card_reader",
            agent_id="vision-observer",
            idempotency_key="request-1",
        )
    guard.complete(ticket, success=True)
    assert guard.public_status()["request_count"] == 1


def test_first_failure_stops_remaining_calls_and_diagnostics_are_sanitized():
    guard = IntegratedDemoGuard(session_id="session-a", enabled=True)
    ticket = guard.authorize(
        session_id="session-a",
        action="suspect_initial",
        agent_id="yoon-seojin",
        idempotency_key="request-1",
    )
    guard.complete(
        ticket,
        success=False,
        diagnostics={
            "error_category": "schema_validation",
            "provider": "fake",
            "api_key": "must-not-survive",
            "prompt": "must-not-survive",
            "raw_response": "must-not-survive",
            "token_usage": {
                "total_token_count": 3,
                "credential": "must-not-survive",
            },
        },
    )
    status = guard.public_status()
    assert status["stopped"] is True
    assert status["stop_reason"] == "schema_validation"
    assert status["records"][0]["diagnostics"] == {
        "provider": "fake",
        "error_category": "schema_validation",
        "token_usage": {"total_token_count": 3},
    }
    with pytest.raises(IntegratedDemoPolicyError, match="stopped"):
        guard.authorize(
            session_id="session-a",
            action="vision_card_reader",
            agent_id="vision-observer",
            idempotency_key="request-2",
        )


def test_hard_cap_is_fixed_at_four_and_cannot_be_relaxed():
    assert DEMO_HTTP_HARD_CAP == 4
    with pytest.raises(ValueError, match="must remain 4"):
        IntegratedDemoGuard(session_id="session-a", enabled=True, hard_cap=5)
