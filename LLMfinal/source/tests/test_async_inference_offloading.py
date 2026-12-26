from __future__ import annotations

import asyncio
import time
from threading import Event, Timer

import httpx
import pytest

import ai_case_file.main as main_module


COORDINATES = [
    (0.10, 0.70),
    (0.50, 0.30),
    (0.91, 0.25),
    (0.82, 0.56),
    (0.88, 0.75),
]


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def create_session() -> str:
    response = request(
        "POST",
        "/api/sessions",
        json={"case_id": "ai-lab-secret"},
    )
    assert response.status_code == 200
    return response.json()["session"]["id"]


def discover_all(session_id: str) -> None:
    for x, y in COORDINATES:
        response = request(
            "POST",
            f"/api/sessions/{session_id}/inspect",
            json={"x": x, "y": y},
        )
        assert response.status_code == 200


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
        "reasoning": (
            "출입과 USB 기록, 보안 봉인의 시간 관계 및 "
            "자료 유출 가능 동기를 함께 검토했습니다."
        ),
        "contradiction_analysis": (
            "퇴근 후 돌아오지 않았다는 진술은 "
            "22시 41분 출입 기록과 충돌합니다."
        ),
        "contradiction_links": [
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_access_log"},
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_usb_log"},
        ],
        "alternative_analysis": (
            "정비 기록과 각 인물의 접근 권한을 비교해 "
            "다른 용의자 가능성과 한계를 검토했습니다."
        ),
        "alternative_suspect_ids": ["park-minho", "choi-harin"],
    }


def assert_health_is_responsive_while_blocked(
    monkeypatch: pytest.MonkeyPatch,
    service: object,
    method_name: str,
    path: str,
    payload: dict,
) -> None:
    """A slow synchronous provider call must not hold the ASGI event loop."""
    entered = Event()
    release = Event()
    entered_at: list[float] = []
    original = getattr(service, method_name)

    def blocked_call(*args, **kwargs):
        entered_at.append(time.monotonic())
        entered.set()
        if not release.wait(timeout=4):
            raise TimeoutError("test did not release the simulated provider")
        return original(*args, **kwargs)

    monkeypatch.setattr(service, method_name, blocked_call)

    async def exercise() -> None:
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            pending_request = asyncio.create_task(
                client.post(path, json=payload)
            )
            try:
                # Wait off-loop so a deliberately blocking regression cannot
                # prevent the watchdog thread from releasing the fake call.
                assert await asyncio.to_thread(entered.wait, 1.0), (
                    f"{method_name} was not reached"
                )
                health_response = await client.get("/api/health")
                health_latency = time.monotonic() - entered_at[0]
                assert health_response.status_code == 200
                assert health_latency < 1.0, (
                    f"/api/health was delayed {health_latency:.2f}s "
                    f"while {method_name} was running"
                )
            finally:
                release.set()

            response = await pending_request
            assert response.status_code == 200, response.text

    # If the endpoint accidentally runs the fake provider synchronously on
    # the event loop, this independent timer releases it so the test fails
    # cleanly instead of deadlocking the test process.
    watchdog = Timer(2.0, release.set)
    watchdog.daemon = True
    watchdog.start()
    try:
        asyncio.run(exercise())
    finally:
        release.set()
        watchdog.cancel()


def test_inspect_vlm_call_does_not_block_health(monkeypatch):
    session_id = create_session()
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.vlm,
        "observe_scene_crop",
        f"/api/sessions/{session_id}/inspect",
        {"x": COORDINATES[0][0], "y": COORDINATES[0][1]},
    )


def test_suspect_interrogation_does_not_block_health(monkeypatch):
    session_id = create_session()
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.suspect_dialogue,
        "interrogate",
        f"/api/sessions/{session_id}/chat",
        {
            "target": "suspect",
            "suspect_id": "yoon-seojin",
            "message": "사건 당일 행적을 설명해 주세요.",
        },
    )


def test_detective_response_does_not_block_health(monkeypatch):
    session_id = create_session()
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.detective_dialogue,
        "respond",
        f"/api/sessions/{session_id}/chat",
        {
            "target": "mentor",
            "message": "윤서진이 의심스럽지만 아직 단정할 수 없다고 생각해.",
            "hint_requested": False,
        },
    )



def test_legacy_assistant_reply_does_not_block_health(monkeypatch):
    session_id = create_session()
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.assistant,
        "reply",
        f"/api/sessions/{session_id}/chat",
        {
            "target": "investigator",
            "message": "현재까지 확인한 내용을 요약해 주세요.",
        },
    )


def test_report_feedback_does_not_block_health(monkeypatch):
    session_id = create_session()
    discover_all(session_id)
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.feedback_service,
        "generate_reasoning_feedback",
        f"/api/sessions/{session_id}/report",
        report_payload(),
    )


def test_judge_analysis_does_not_block_health(monkeypatch):
    session_id = create_session()
    discover_all(session_id)
    assert_health_is_responsive_while_blocked(
        monkeypatch,
        main_module.judge_service,
        "analyze",
        f"/api/sessions/{session_id}/report",
        report_payload(),
    )


def test_concurrent_reports_are_accepted_only_once(monkeypatch):
    session_id = create_session()
    discover_all(session_id)
    original = main_module.feedback_service.generate_reasoning_feedback

    def slow_feedback(*args, **kwargs):
        time.sleep(0.2)
        return original(*args, **kwargs)

    monkeypatch.setattr(
        main_module.feedback_service,
        "generate_reasoning_feedback",
        slow_feedback,
    )

    async def submit_twice():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await asyncio.gather(*(
                client.post(
                    f"/api/sessions/{session_id}/report",
                    json=report_payload(),
                )
                for _ in range(2)
            ))

    responses = asyncio.run(submit_twice())

    assert sorted(item.status_code for item in responses) == [200, 409]
    session, _ = main_module.session_and_case(session_id)
    assert len(session.investigation_reports) == 1
    assert session.attempts == 1
