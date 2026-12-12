import base64
import json

import pytest

from ai_case_file.gemini_transport import GeminiHTTPResponse, GeminiVisionTransport
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.stage013b_experiment import (
    MAX_HTTP_REQUESTS,
    CountingHTTPTransport,
    experiment_plan,
    merge_after_human_review,
    run_experiment_step,
)
from ai_case_file.vlm import VISION_PROMPT, VisualAnalyzer


def response_text():
    return json.dumps(
        {
            "observations": [
                {
                    "object_description": "벽에 부착된 작은 검은색 전자 장치",
                    "visible_features": ["초록색 표시등", "직사각형 형태"],
                    "condition": "뚜렷한 손상은 보이지 않습니다.",
                    "visible_text": [],
                    "certainty": "medium",
                }
            ],
            "limitations": ["이미지만으로 사용 기록이나 사용자를 확인할 수 없습니다."],
        },
        ensure_ascii=False,
    )


class SimulatedHTTP:
    def __init__(self, *, status=200, simulate_real=False):
        self.status = status
        self.is_real_network = simulate_real
        self.calls = []

    def post_json(self, **kwargs):
        self.calls.append(kwargs)
        if self.status != 200:
            return GeminiHTTPResponse(
                self.status, {"error": {"status": "UNAVAILABLE", "message": "not stored"}}
            )
        return GeminiHTTPResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {"parts": [{"text": response_text()}]},
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 50,
                    "candidatesTokenCount": 20,
                    "totalTokenCount": 70,
                },
            },
        )


def approvals(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-only-placeholder")
    return {
        "execute": True,
        "approved_external_data": True,
        "confirmed_free_tier": True,
        "confirmed_no_billing": True,
        "accepted_free_service_review_terms": True,
    }


def test_plan_freezes_six_ordered_cases_and_no_network_data():
    plan = experiment_plan()
    assert len(plan["cases"]) == 6
    assert plan["maximum_http_requests"] == 6
    assert plan["automatic_retries"] == 0
    assert plan["one_request_per_review_step"] is True
    assert plan["benchmark_status"] == "NOT_RUN"
    assert plan["authoring_status"] == "DEVELOPER_DRAFT_NOT_HUMAN_RATED"
    assert plan["cases"][0]["id"] == "access-reader-identification"
    assert plan["cases"][-1]["id"] == "same-question-different-images"
    assert all(item["result"] == "NOT_RUN" for item in plan["cases"])


def test_crop_diagnostics_are_real_png_and_benchmark_boxes_match():
    plan = experiment_plan()
    for item in plan["cases"]:
        crop = item["crop"]
        assert crop["mime_type"] == "image/png"
        assert crop["byte_size"] > 100
        assert crop["width"] > 0 and crop["height"] > 0
        assert len(crop["sha256"]) == 64
    assert plan["source_asset"]["width"] == 1672
    assert plan["source_asset"]["height"] == 941
    assert plan["cases"][0]["crop"]["crop_box"] == [1496, 188, 1572, 320]
    assert plan["cases"][4]["crop"]["crop_box"] == [59, 546, 660, 866]
    assert plan["cases"][5]["crop"]["sha256"] == plan["cases"][4]["crop"]["sha256"]
    from ai_case_file.stage013b_experiment import _load_benchmark, _public_evidence

    image_path, evidence = _public_evidence()
    for benchmark_case in _load_benchmark()["cases"]:
        hotspot_id = benchmark_case["hotspot_id"]
        if hotspot_id in evidence:
            _, box, _, _ = VisualAnalyzer.prepare_crop(image_path, evidence[hotspot_id])
            assert list(box) == benchmark_case["pixel_crop"]
        elif hotspot_id == "comparison-pair":
            boxes = []
            for comparison_id in benchmark_case["comparison_hotspot_ids"]:
                _, box, _, _ = VisualAnalyzer.prepare_crop(
                    image_path, evidence[comparison_id]
                )
                boxes.append(list(box))
            assert boxes == benchmark_case["comparison_pixel_crops"]


def test_payload_has_actual_image_bytes_but_no_case_labels():
    plan = experiment_plan()
    first = plan["cases"][0]
    from ai_case_file.stage013b_experiment import _public_evidence

    image_path, evidence = _public_evidence()
    _, _, image_bytes, mime_type = VisualAnalyzer.prepare_crop(
        image_path, evidence[first["hotspot_id"]]
    )
    transport = GeminiVisionTransport(
        http_transport=SimulatedHTTP(),
        gate=RemoteProviderGate("gemini", True, "GEMINI_API_KEY", True),
        credential_provider=lambda: "test-only-placeholder",
    )
    payload = transport.build_vision_payload(
        image_bytes=image_bytes, mime_type=mime_type, prompt=VISION_PROMPT
    )
    inline = payload["contents"][0]["parts"][1]["inlineData"]
    assert base64.b64decode(inline["data"]) == image_bytes
    serialized = json.dumps(payload, ensure_ascii=False).casefold()
    assert first["hotspot_id"] not in serialized
    assert "출입 카드 리더 기록" not in serialized
    assert "윤서진" not in serialized
    assert "solution" not in serialized


def test_dry_run_performs_zero_http_requests():
    fake = SimulatedHTTP(simulate_real=True)
    result = run_experiment_step(http_transport=fake)
    assert result["status"] == "NOT_RUN"
    assert result["http_request_count"] == 0
    assert fake.calls == []


def test_execute_requires_every_explicit_approval(monkeypatch):
    fake = SimulatedHTTP(simulate_real=True)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only-placeholder")
    with pytest.raises(RuntimeError, match="Explicit approval"):
        run_experiment_step(execute=True, http_transport=fake)
    assert fake.calls == []


def test_simulated_success_uses_one_request_and_requires_human_review(monkeypatch):
    fake = SimulatedHTTP(simulate_real=True)
    result = run_experiment_step(http_transport=fake, **approvals(monkeypatch))
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["http_request_count"] == 1
    assert len(fake.calls) == 1
    record = result["results"][0]
    assert record["automatic_result"] == "PASS"
    assert record["human_quality_review"] == "NOT_REVIEWED"
    assert record["semantic_result"] == "NOT_EVALUATED"
    assert record["accepted_observation"] is not None
    rendered = json.dumps(result, ensure_ascii=False)
    assert "test-only-placeholder" not in rendered
    assert "inlineData" not in rendered
    assert "iVBOR" not in rendered
    assert VISION_PROMPT not in rendered


def test_http_failure_stops_and_does_not_store_failed_raw(monkeypatch):
    fake = SimulatedHTTP(status=503, simulate_real=True)
    result = run_experiment_step(http_transport=fake, **approvals(monkeypatch))
    assert result["status"] == "STOPPED_EARLY"
    assert result["http_request_count"] == 1
    record = result["results"][0]
    assert record["accepted_observation"] is None
    assert record["fallback"] is True
    assert record["automatic_result"] == "FAIL"
    assert record["diagnostics"]["error_category"] == "http_error"
    assert "not stored" not in json.dumps(result, ensure_ascii=False)


def test_human_pass_is_required_before_next_case(monkeypatch):
    first = run_experiment_step(
        http_transport=SimulatedHTTP(simulate_real=True), **approvals(monkeypatch)
    )
    reviewed = merge_after_human_review(first)
    assert reviewed["status"] == "READY_FOR_NEXT_CASE"
    assert reviewed["results"][0]["human_quality_review"] == "PASS"
    second = run_experiment_step(
        case_index=1,
        http_transport=SimulatedHTTP(simulate_real=True),
        **approvals(monkeypatch),
    )
    merged = merge_after_human_review(first, second)
    assert merged["http_request_count"] == 2
    assert len(merged["results"]) == 2
    assert merged["results"][0]["semantic_result"] == "PASS"
    assert merged["results"][1]["human_quality_review"] == "NOT_REVIEWED"


def test_failed_next_case_is_preserved_without_retry(monkeypatch):
    first = run_experiment_step(
        http_transport=SimulatedHTTP(simulate_real=True), **approvals(monkeypatch)
    )
    failed_second = run_experiment_step(
        case_index=1,
        http_transport=SimulatedHTTP(status=503, simulate_real=True),
        **approvals(monkeypatch),
    )
    merged = merge_after_human_review(first, failed_second)
    assert merged["status"] == "STOPPED_EARLY"
    assert merged["http_request_count"] == 2
    assert len(merged["results"]) == 2
    assert merged["results"][0]["human_quality_review"] == "PASS"
    assert merged["results"][1]["automatic_result"] == "FAIL"
    assert merged["results"][1]["accepted_observation"] is None


def test_counting_transport_enforces_six_request_hard_cap():
    fake = SimulatedHTTP()
    counted = CountingHTTPTransport(fake)
    for _ in range(MAX_HTTP_REQUESTS):
        counted.post_json(url="https://example.invalid", headers={}, payload={}, timeout_seconds=1)
    with pytest.raises(RuntimeError, match="request limit"):
        counted.post_json(url="https://example.invalid", headers={}, payload={}, timeout_seconds=1)
    assert counted.request_count == MAX_HTTP_REQUESTS
    assert len(fake.calls) == MAX_HTTP_REQUESTS


def test_defaults_remain_safe_after_simulated_execution(monkeypatch):
    monkeypatch.setenv("AI_CASE_EXTERNAL_CALLS_ENABLED", "false")
    monkeypatch.setenv("AI_CASE_VLM_PROVIDER", "metadata")
    run_experiment_step(
        http_transport=SimulatedHTTP(simulate_real=True), **approvals(monkeypatch)
    )
    assert __import__("os").environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] == "false"
    assert __import__("os").environ["AI_CASE_VLM_PROVIDER"] == "metadata"
