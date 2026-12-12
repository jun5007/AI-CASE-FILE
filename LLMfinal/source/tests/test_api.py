import asyncio
import json
from pathlib import Path

import httpx

from ai_case_file.main import app, assistant
from ai_case_file.repository import PROJECT_ROOT


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_health_and_case_do_not_leak_solution():
    health = request("GET", "/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    response = request("GET", "/api/cases")
    assert response.status_code == 200
    body = response.json()[0]
    assert body["evidence_count"] == 5
    assert len(body["hotspots"]) == 5
    assert "solution" not in body
    assert "reasoning_rubric" not in body
    assert all("statements" not in suspect for suspect in body["suspects"])
    public_case = json.loads((PROJECT_ROOT / "cases" / "ai-lab-secret.json").read_text(encoding="utf-8"))
    assert "solution" not in public_case

    private_route = request("GET", "/static/../cases/private/ai-lab-secret.solution.json")
    assert private_route.status_code in {404, 405}
    evaluation_route = request("GET", "/static/../cases/private/ai-lab-secret.evaluation.json")
    assert evaluation_route.status_code in {404, 405}


def test_final_report_form_is_served():
    response = request("GET", "/")
    assert response.status_code == 200
    html = response.text
    for field_id in (
        "reasoning-input",
        "contradiction-input",
        "contradiction-suspect-1",
        "contradiction-evidence-1",
        "alternative-suspects",
        "alternative-input",
    ):
        assert f'id="{field_id}"' in html


def test_session_inspection_chat_and_validation():
    original_provider = assistant.provider
    assistant.provider = "rules"
    created = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    assert created.status_code == 200
    session_id = created.json()["session"]["id"]

    inspected = request(
        "POST",
        f"/api/sessions/{session_id}/inspect", json={"x": 0.10, "y": 0.70}
    )
    assert inspected.status_code == 200
    assert inspected.json()["evidence"]["id"] == "ev_usb_case"

    chat = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={"message": "범인이 누구야?", "target": "investigator"},
    )
    assert chat.status_code == 200
    assert "대신 지목" in chat.json()["reply"]
    assert chat.json()["mode"] == "fallback"
    assistant.provider = original_provider

    invalid = request(
        "POST",
        f"/api/sessions/{session_id}/inspect", json={"x": 2, "y": 0.5}
    )
    assert invalid.status_code == 422


def test_solve_api_hides_verdict_during_brute_force():
    cases = request("GET", "/api/cases").json()
    suspects = cases[0]["suspects"]
    created = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    session_id = created.json()["session"]["id"]

    payloads = []
    for suspect in suspects:
        response = request(
            "POST", f"/api/sessions/{session_id}/solve",
            json={"culprit_id": suspect["id"], "evidence_ids": []},
        )
        assert response.status_code == 200
        payloads.append(response.json())

    assert all(item["verdict_revealed"] is False for item in payloads)
    assert all(item["culprit_correct"] is None for item in payloads)
    assert all(item["rationale"] is None for item in payloads)
    assert len({item["message"] for item in payloads}) == 1


def test_complete_case_can_still_be_solved_through_api():
    created = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    session_id = created.json()["session"]["id"]
    coordinates = [(0.10, 0.70), (0.50, 0.30), (0.91, 0.25), (0.82, 0.56), (0.88, 0.75)]
    evidence_ids = []
    for x, y in coordinates:
        inspected = request(
            "POST", f"/api/sessions/{session_id}/inspect", json={"x": x, "y": y}
        )
        assert inspected.status_code == 200
        evidence_ids.append(inspected.json()["evidence"]["id"])

    solved = request(
        "POST", f"/api/sessions/{session_id}/solve",
        json={"culprit_id": "yoon-seojin", "evidence_ids": evidence_ids},
    )

    assert solved.status_code == 200
    assert solved.json()["solved"] is True
    assert solved.json()["verdict_revealed"] is True
    assert solved.json()["rationale"]


def complete_report_payload(evidence_ids, culprit_id="yoon-seojin"):
    return {
        "culprit_id": culprit_id,
        "evidence_ids": evidence_ids,
        "reasoning": "출입 기록과 USB 사용 기록, 물리적 봉인 흔적을 시간 순서로 연결했습니다.",
        "contradiction_analysis": "퇴근 뒤 돌아오지 않았다는 진술이 22시 41분 출입 및 22시 43분 활동과 충돌합니다.",
        "contradiction_links": [
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_access_log"},
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_usb_log"},
        ],
        "alternative_analysis": "다른 두 용의자의 접근 권한과 정비 기록을 비교해 대안 가능성을 검토했습니다.",
        "alternative_suspect_ids": ["park-minho", "choi-harin"],
    }


def test_final_report_api_stores_reasoning_and_returns_separate_evaluation():
    created = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    session_id = created.json()["session"]["id"]
    evidence_ids = []
    for x, y in [(0.10, 0.70), (0.50, 0.30), (0.91, 0.25), (0.82, 0.56), (0.88, 0.75)]:
        result = request(
            "POST", f"/api/sessions/{session_id}/inspect", json={"x": x, "y": y}
        )
        evidence_ids.append(result.json()["evidence"]["id"])

    submitted = request(
        "POST",
        f"/api/sessions/{session_id}/report",
        json=complete_report_payload(evidence_ids),
    )

    assert submitted.status_code == 200
    body = submitted.json()
    assert body["verdict"]["solved"] is True
    assert body["evaluation"]["verified_score"] == 70
    assert body["evaluation"]["overall_score"] is None
    assert body["evaluation"]["categories"]["logical_reasoning"]["status"] == "NOT_EVALUATED"
    assert body["feedback"]["logical_score"] is None
    assert body["feedback"]["logical_status"] == "NOT_EVALUATED"
    assert body["feedback"]["mode"] == "rules"
    assert body["feedback"]["validation_status"] == "VALIDATED"

    stored = request("GET", f"/api/sessions/{session_id}").json()
    reports = stored["session"]["investigation_reports"]
    assert len(reports) == 1
    assert reports[0]["request"]["reasoning"].startswith("출입 기록")
    assert reports[0]["feedback"]["provider"] == "rules"

    ui_script = request("GET", "/static/app.js")
    assert ui_script.status_code == 200
    assert "실험적 자연어 추론 피드백" in ui_script.text
    assert "검증 점수 70점과 전체 점수를 변경하지 않습니다" in ui_script.text

    duplicate = request(
        "POST",
        f"/api/sessions/{session_id}/report",
        json=complete_report_payload(evidence_ids),
    )
    assert duplicate.status_code == 409


def test_final_report_api_rejects_unknown_and_undiscovered_evidence():
    created = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    session_id = created.json()["session"]["id"]
    request(
        "POST", f"/api/sessions/{session_id}/inspect", json={"x": 0.10, "y": 0.70}
    )

    unknown = complete_report_payload(["ev_not_real"])
    unknown["contradiction_links"] = []
    response = request("POST", f"/api/sessions/{session_id}/report", json=unknown)
    assert response.status_code == 400
    assert "존재하지 않는 증거" in response.json()["detail"]

    undiscovered = complete_report_payload(["ev_usb_case", "ev_access_log"])
    undiscovered["contradiction_links"] = []
    response = request("POST", f"/api/sessions/{session_id}/report", json=undiscovered)
    assert response.status_code == 400
    assert "발견하지 않은 증거" in response.json()["detail"]
