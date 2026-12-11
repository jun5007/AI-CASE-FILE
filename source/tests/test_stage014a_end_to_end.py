import asyncio
import json

import httpx
import pytest

import ai_case_file.main as main_module
from ai_case_file.gemini_transport import UrllibGeminiHTTPTransport
from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.vlm import VisualAnalyzer


COORDINATES = [
    (0.10, 0.70),
    (0.50, 0.30),
    (0.91, 0.25),
    (0.82, 0.56),
    (0.88, 0.75),
]


@pytest.fixture(autouse=True)
def forbid_external_http(monkeypatch):
    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("Stage 014-A must not call Gemini")

    monkeypatch.setattr(UrllibGeminiHTTPTransport, "post_json", fail_if_called)


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def create_session():
    response = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    assert response.status_code == 200
    return response.json()["session"]["id"]


def discover_all(session_id: str):
    results = []
    for x, y in COORDINATES:
        response = request(
            "POST",
            f"/api/sessions/{session_id}/inspect",
            json={"x": x, "y": y},
        )
        assert response.status_code == 200
        results.append(response.json())
    return results


def report_payload(culprit_id="yoon-seojin"):
    alternatives = (
        ["park-minho", "choi-harin"]
        if culprit_id == "yoon-seojin"
        else ["yoon-seojin", "choi-harin"]
    )
    return {
        "culprit_id": culprit_id,
        "evidence_ids": [
            "ev_usb_case",
            "ev_usb_log",
            "ev_access_log",
            "ev_maintenance_note",
            "ev_broken_seal",
        ],
        "reasoning": "출입과 USB 기록, 보안 봉인의 시간 관계 및 자료 유출 가능 동기를 함께 검토했습니다.",
        "contradiction_analysis": "퇴근 후 돌아오지 않았다는 진술은 22시 41분 출입 기록과 충돌합니다.",
        "contradiction_links": [
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_access_log"},
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_usb_log"},
        ],
        "alternative_analysis": "정비 기록과 각 인물의 접근 권한을 비교해 다른 용의자 가능성과 한계를 검토했습니다.",
        "alternative_suspect_ids": alternatives,
    }


def test_safe_default_full_play_reaches_truth_without_external_ai():
    health = request("GET", "/api/health").json()
    assert health["suspect_dialogue"]["provider"] == "rules"
    assert health["detective_dialogue"]["provider"] == "rules"
    assert health["independent_judge"]["mode"] == "disabled"
    assert health["vlm"]["mode"] == "metadata"
    assert health["vlm"]["actual_model"] is False

    session_id = create_session()
    initial = request("GET", f"/api/sessions/{session_id}").json()
    assert initial["evidence"] == []
    serialized = json.dumps(initial, ensure_ascii=False)
    case = load_case("ai-lab-secret")
    assert case.solution.rationale not in serialized
    assert "truth_timeline" not in serialized

    inspections = discover_all(session_id)
    assert {item["evidence"]["id"] for item in inspections} == {
        "ev_usb_case", "ev_usb_log", "ev_access_log",
        "ev_maintenance_note", "ev_broken_seal",
    }
    assert all(item["visual_analysis"]["mode"] == "metadata" for item in inspections)
    assert all(item["visual_analysis"]["actual_model"] is False for item in inspections)
    crop = request(
        "GET", f"/api/sessions/{session_id}/scene-crops/ev_usb_log"
    )
    assert crop.status_code == 200
    assert crop.headers["content-type"] == "image/png"

    for suspect_id in ("yoon-seojin", "park-minho", "choi-harin"):
        reply = request(
            "POST",
            f"/api/sessions/{session_id}/chat",
            json={
                "target": "suspect",
                "suspect_id": suspect_id,
                "message": "사건 당일 행적을 설명해 주세요.",
            },
        )
        assert reply.status_code == 200
        assert reply.json()["provider"] == "rules"
        assert reply.json()["mode"] == "rules"

    followup = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={
            "target": "suspect",
            "suspect_id": "yoon-seojin",
            "message": "앞서 말한 퇴근 시각을 다시 확인해 주세요.",
        },
    )
    assert followup.status_code == 200
    yoon_memory = request(
        "GET", f"/api/sessions/{session_id}/agents/yoon-seojin/memory"
    ).json()["turns"]
    park_memory = request(
        "GET", f"/api/sessions/{session_id}/agents/park-minho/memory"
    ).json()["turns"]
    assert len(yoon_memory) == 4
    assert len(park_memory) == 2
    assert not any("앞서 말한 퇴근" in item["content"] for item in park_memory)

    hypothesis = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={
            "target": "mentor",
            "message": "윤서진이 의심스럽지만 아직 단정할 수 없다고 생각해.",
            "hint_requested": False,
        },
    ).json()
    assert hypothesis["provider"] == hypothesis["mode"] == "rules"
    assert hypothesis["hint_authorized"] is False
    hint = request(
        "POST",
        f"/api/sessions/{session_id}/chat",
        json={
            "target": "mentor",
            "message": "현재 발견한 증거 범위에서 힌트를 하나 알려 줘.",
            "hint_requested": True,
        },
    ).json()
    assert hint["provider"] == "rules"
    assert hint["hint_authorized"] is True

    submitted = request(
        "POST", f"/api/sessions/{session_id}/report", json=report_payload()
    )
    assert submitted.status_code == 200
    result = submitted.json()
    assert result["verdict"]["solved"] is True
    assert result["evaluation"]["verified_score"] == 70
    assert result["evaluation"]["verified_max"] == 70
    assert result["evaluation"]["overall_score"] is None
    assert result["evaluation"]["pending_points"] == 30
    assert result["evaluation"]["categories"]["logical_reasoning"]["status"] == "NOT_EVALUATED"
    assert result["feedback"]["mode"] == "rules"
    assert result["judge_analysis"]["mode"] == "disabled"
    assert result["judge_analysis"]["logical_status"] == "NOT_EVALUATED"
    assert result["judge_analysis"]["logical_score"] is None
    assert len(result["truth_timeline"]["steps"]) == 7

    restored = request("GET", f"/api/sessions/{session_id}").json()
    assert len(restored["session"]["investigation_reports"]) == 1
    assert len(restored["evidence"]) == 5
    truth = request("GET", f"/api/sessions/{session_id}/truth-timeline")
    assert truth.status_code == 200
    assert len(truth.json()["steps"]) == 7


def test_wrong_conclusion_still_gets_separate_score_and_truth():
    session_id = create_session()
    discover_all(session_id)
    response = request(
        "POST",
        f"/api/sessions/{session_id}/report",
        json=report_payload("park-minho"),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"]["culprit_correct"] is False
    assert body["evaluation"]["verified_score"] == 70
    assert body["evaluation"]["overall_score"] is None
    assert body["truth_timeline"]["culprit"]["id"] == "yoon-seojin"


def test_undiscovered_duplicate_and_cross_session_access_are_blocked():
    first = create_session()
    second = create_session()
    assert first != second
    assert request(
        "GET", f"/api/sessions/{first}/scene-crops/ev_usb_case"
    ).status_code == 403
    assert request("GET", f"/api/sessions/{first}/truth-timeline").status_code == 403
    discover_all(first)
    assert request(
        "POST", f"/api/sessions/{first}/report", json=report_payload()
    ).status_code == 200
    assert request(
        "POST", f"/api/sessions/{first}/report", json=report_payload()
    ).status_code == 409
    assert request("GET", f"/api/sessions/{second}/truth-timeline").status_code == 403
    assert request(
        "GET", f"/api/sessions/{second}/scene-crops/ev_usb_case"
    ).status_code == 403
    assert request(
        "GET", f"/api/sessions/{second}/agents/yoon-seojin/memory"
    ).json()["turns"] == []


def test_visual_provider_failure_falls_back_without_blocking_case(monkeypatch):
    class BrokenVision:
        provider = "gemini"
        model = "simulated-unavailable"

        def public_status(self):
            return {"ready": False, "actual_model": False, "external_calls_enabled": False}

        def observe_image(self, **_kwargs):
            raise RuntimeError("simulated local provider failure")

    monkeypatch.setattr(main_module, "vlm", VisualAnalyzer(transport=BrokenVision()))
    session_id = create_session()
    inspections = discover_all(session_id)
    assert all(item["visual_analysis"]["mode"] == "fallback" for item in inspections)
    assert all(item["visual_analysis"]["actual_model"] is False for item in inspections)
    state = request("GET", f"/api/sessions/{session_id}").json()
    assert len(state["evidence"]) == 5
    submitted = request(
        "POST", f"/api/sessions/{session_id}/report", json=report_payload()
    )
    assert submitted.status_code == 200
    assert submitted.json()["evaluation"]["verified_score"] == 70


def test_stage013b_failure_record_is_preserved_and_not_upgraded():
    artifact = json.loads(
        (PROJECT_ROOT / "artifacts" / "stage013b_gemini_results.json").read_text(
            encoding="utf-8"
        )
    )
    assert artifact["http_request_count"] == 2
    assert artifact["status"] == "STOPPED_EARLY"
    assert artifact["results"][0]["human_quality_review"] == "PASS"
    assert artifact["results"][1]["id"] == "workstation-object-observation"
    assert artifact["results"][1]["automatic_result"] == "FAIL"
    assert artifact["results"][1]["accepted_observation"] is None
    assert artifact["results"][1]["mode"] == "RESULT_NOT_RECOVERED"


def test_ui_contract_restores_session_draft_and_shows_safe_modes():
    html = (PROJECT_ROOT / "static" / "index.html").read_text(encoding="utf-8")
    script = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")
    styles = (PROJECT_ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert 'id="provider-status"' in html
    assert "범행 동기 추론" in html
    assert "sessionStorage" in script
    assert "restoreOrCreateSession" in script
    assert "restoreReportDraft" in script
    assert "renderReportResult(latest)" in script
    assert "응답 기다리는 중" in script
    assert "보고서 제출 중" in script
    assert "window.confirm(" in script
    assert "result.mode" in script and "analysis.actual_model" in script
    assert "외부 호출" in script
    assert '@media (max-width: 700px)' in styles
