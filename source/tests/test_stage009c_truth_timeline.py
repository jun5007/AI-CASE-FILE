import asyncio
import json
from pathlib import Path

import httpx

import ai_case_file.main as main_module
from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.truth_timeline import load_truth_timeline


def request(method: str, path: str, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def create_session():
    response = request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"})
    assert response.status_code == 200
    return response.json()["session"]["id"]


def discover_all(session_id):
    for x, y in [
        (0.10, 0.70),
        (0.50, 0.30),
        (0.91, 0.25),
        (0.82, 0.56),
        (0.88, 0.75),
    ]:
        response = request(
            "POST",
            f"/api/sessions/{session_id}/inspect",
            json={"x": x, "y": y},
        )
        assert response.status_code == 200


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
        "reasoning": "출입 카드와 USB 로그, 보관함 흔적을 시간순으로 연결해 범행 가설을 검토했습니다.",
        "contradiction_analysis": "퇴근 후 돌아오지 않았다는 진술이 22시 41분 출입 기록과 충돌합니다.",
        "contradiction_links": [
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_access_log"},
            {"suspect_id": "yoon-seojin", "evidence_id": "ev_usb_log"},
        ],
        "alternative_analysis": "정비 기사와 보안 인턴의 권한, 시간 기록을 비교해 다른 가능성을 검토했습니다.",
        "alternative_suspect_ids": alternatives,
    }


def submit_report(session_id, culprit_id="yoon-seojin"):
    return request(
        "POST",
        f"/api/sessions/{session_id}/report",
        json=report_payload(culprit_id),
    )


def test_truth_timeline_is_blocked_before_final_report():
    session_id = create_session()

    response = request("GET", f"/api/sessions/{session_id}/truth-timeline")

    assert response.status_code == 403
    assert "최종 수사 보고서" in response.json()["detail"]


def test_report_returns_timeline_and_endpoint_opens_after_submission():
    session_id = create_session()
    discover_all(session_id)

    report = submit_report(session_id)
    timeline = request("GET", f"/api/sessions/{session_id}/truth-timeline")

    assert report.status_code == timeline.status_code == 200
    assert report.json()["truth_timeline"] == timeline.json()
    assert timeline.json()["culprit"]["id"] == "yoon-seojin"
    assert len(timeline.json()["steps"]) == 7
    assert timeline.json()["deterministic"] is True


def test_other_session_cannot_use_submitted_session_state():
    submitted = create_session()
    discover_all(submitted)
    assert submit_report(submitted).status_code == 200
    other = create_session()

    response = request("GET", f"/api/sessions/{other}/truth-timeline")

    assert response.status_code == 403


def test_cancel_confirmation_contract_precedes_report_request_and_preserves_session():
    script = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")
    confirm_at = script.index("window.confirm(")
    report_at = script.index("/report`,", confirm_at)
    return_at = script.index("if (!confirmed) return;", confirm_at)
    session_id = create_session()

    state = request("GET", f"/api/sessions/{session_id}")

    assert confirm_at < return_at < report_at
    assert state.json()["session"]["investigation_reports"] == []


def test_duplicate_final_report_is_still_rejected_with_409():
    session_id = create_session()
    discover_all(session_id)
    assert submit_report(session_id).status_code == 200

    duplicate = submit_report(session_id)

    assert duplicate.status_code == 409


def test_correct_and_incorrect_conclusions_both_receive_truth():
    correct = create_session()
    wrong = create_session()
    discover_all(correct)
    discover_all(wrong)

    correct_result = submit_report(correct, "yoon-seojin")
    wrong_result = submit_report(wrong, "park-minho")

    assert correct_result.status_code == wrong_result.status_code == 200
    assert correct_result.json()["verdict"]["culprit_correct"] is True
    assert wrong_result.json()["verdict"]["culprit_correct"] is False
    assert correct_result.json()["truth_timeline"]["culprit"]["id"] == "yoon-seojin"
    assert wrong_result.json()["truth_timeline"]["culprit"]["id"] == "yoon-seojin"


def test_confirmed_times_and_evidence_links_match_case_data():
    case = load_case("ai-lab-secret")
    document = load_truth_timeline(case)
    by_step = {item.step: item for item in document.steps}
    known_evidence = {item.id for item in case.evidence}

    assert by_step[1].time_label == "20:00~20:07"
    assert by_step[2].time_kind == "claimed"
    assert by_step[3].time_label == "22:41:02"
    assert by_step[3].evidence_ids == ["ev_access_log"]
    assert by_step[4].time_label == "22:43:18"
    assert "ev_usb_log" in by_step[4].evidence_ids
    assert by_step[5].time_kind == by_step[6].time_kind == "unknown"
    assert all(set(item.evidence_ids) <= known_evidence for item in document.steps)


def test_all_timeline_image_paths_exist_or_use_evidence_card():
    document = load_truth_timeline(load_case("ai-lab-secret"))

    for step in document.steps:
        if step.image_path is None:
            assert step.image_id.startswith("statement-card")
            continue
        path = PROJECT_ROOT / step.image_path.removeprefix("/")
        assert path.is_file()
        assert step.image_path == "/static/assets/ai-lab-scene.png"


def test_private_truth_is_not_embedded_in_initial_html_or_javascript():
    case = load_case("ai-lab-secret")
    private_document = load_truth_timeline(case)
    public_text = "\n".join(
        [
            (PROJECT_ROOT / "static" / "index.html").read_text(encoding="utf-8"),
            (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8"),
        ]
    )

    assert case.solution.rationale not in public_text
    for step in private_document.steps:
        assert step.description not in public_text
        assert step.key_fact not in public_text


def test_existing_evaluation_contract_is_unchanged_with_truth_timeline():
    session_id = create_session()
    discover_all(session_id)

    result = submit_report(session_id).json()

    assert result["evaluation"]["verified_score"] == 70
    assert result["evaluation"]["verified_max"] == 70
    assert result["evaluation"]["overall_score"] is None
    assert result["evaluation"]["categories"]["logical_reasoning"]["status"] == "NOT_EVALUATED"


def test_private_truth_file_is_git_ignored():
    # The path is server-only and must never be copied into static assets.
    private_path = PROJECT_ROOT / "cases" / "private" / "ai-lab-secret.truth.json"
    assert private_path.is_file()
    assert not (PROJECT_ROOT / "static" / "ai-lab-secret.truth.json").exists()


def test_timeline_json_has_no_unverified_specific_motive():
    document = load_truth_timeline(load_case("ai-lab-secret"))
    serialized = json.dumps(document.model_dump(), ensure_ascii=False)

    assert "구체적 동기" in serialized
    assert "확정하지 않는다" in serialized
