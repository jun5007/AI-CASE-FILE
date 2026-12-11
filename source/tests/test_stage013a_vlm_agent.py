import asyncio
import base64
import json
from pathlib import Path

import httpx
import pytest
from PIL import Image

import ai_case_file.main as main_module
from ai_case_file.engine import InvestigationEngine
from ai_case_file.gemini_transport import (
    GeminiHTTPResponse,
    GeminiVisionTransport,
)
from ai_case_file.models import Evidence, Rect
from ai_case_file.provider_policy import RemoteProviderGate
from ai_case_file.repository import PROJECT_ROOT, load_case
from ai_case_file.vlm import VISION_PROMPT, VisualAnalyzer


def structured_response(**updates):
    body = {
        "observations": [
            {
                "object_description": "벽에 부착된 작은 직사각형 전자 장치",
                "visible_features": ["검은색", "초록색 표시등"],
                "condition": "뚜렷한 외관 손상은 확인하기 어렵습니다.",
                "visible_text": [],
                "certainty": "medium",
            }
        ],
        "limitations": ["이미지만으로 사용 기록이나 사용자를 확인할 수 없습니다."],
    }
    body.update(updates)
    return json.dumps(body, ensure_ascii=False)


class FakeHTTP:
    is_real_network = False

    def __init__(self, text=None, status=200, error=None):
        self.text = text or structured_response()
        self.status = status
        self.error = error
        self.calls = []

    def post_json(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        if self.status != 200:
            return GeminiHTTPResponse(
                status_code=self.status,
                body={"error": {"status": "UNAVAILABLE"}},
            )
        return GeminiHTTPResponse(
            status_code=200,
            body={
                "candidates": [
                    {"content": {"parts": [{"text": self.text}]}, "finishReason": "STOP"}
                ],
                "usageMetadata": {
                    "promptTokenCount": 100,
                    "candidatesTokenCount": 30,
                    "totalTokenCount": 130,
                },
            },
        )


def transport(fake, enabled=True):
    return GeminiVisionTransport(
        http_transport=fake,
        gate=RemoteProviderGate("gemini", enabled, "GEMINI_API_KEY", True),
        credential_provider=lambda: "test-only-key",
        max_output_tokens=256,
    )


def api_request(method, path, **kwargs):
    async def send():
        app_transport = httpx.ASGITransport(app=main_module.app)
        async with httpx.AsyncClient(transport=app_transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def case_asset():
    case = load_case("ai-lab-secret")
    return case, PROJECT_ROOT / case.image.removeprefix("/")


def test_registered_crop_is_real_png_with_expected_bounds():
    case, image_path = case_asset()
    evidence = next(item for item in case.evidence if item.id == "ev_access_log")
    crop, box, payload, mime = VisualAnalyzer.prepare_crop(image_path, evidence)
    with Image.open(image_path) as source:
        width, height = source.size
    assert box == (
        round(evidence.hotspot.x * width),
        round(evidence.hotspot.y * height),
        round((evidence.hotspot.x + evidence.hotspot.width) * width),
        round((evidence.hotspot.y + evidence.hotspot.height) * height),
    )
    assert crop.size == (box[2] - box[0], box[3] - box[1])
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")
    assert mime == "image/png"


def test_gemini_payload_contains_decodable_inline_image_and_schema():
    case, image_path = case_asset()
    evidence = case.evidence[0]
    _, _, image_bytes, mime = VisualAnalyzer.prepare_crop(image_path, evidence)
    adapter = transport(FakeHTTP())
    payload = adapter.build_vision_payload(
        image_bytes=image_bytes, mime_type=mime, prompt=VISION_PROMPT
    )
    inline = payload["contents"][0]["parts"][1]["inlineData"]
    assert inline["mimeType"] == mime
    assert base64.b64decode(inline["data"]) == image_bytes
    config = payload["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert set(config["responseJsonSchema"]["properties"]) == {
        "observations", "limitations"
    }
    serialized = json.dumps(payload).casefold()
    assert "ev_usb_case" not in serialized
    assert case.evidence[0].title.casefold() not in serialized


def test_same_question_with_different_crops_sends_different_image_bytes():
    case, image_path = case_asset()
    adapter = transport(FakeHTTP())
    payloads = []
    for evidence in (case.evidence[0], case.evidence[2]):
        _, _, content, mime = VisualAnalyzer.prepare_crop(image_path, evidence)
        payloads.append(adapter.build_vision_payload(
            image_bytes=content, mime_type=mime, prompt=VISION_PROMPT
        ))
    first = payloads[0]["contents"][0]["parts"][1]["inlineData"]["data"]
    second = payloads[1]["contents"][0]["parts"][1]["inlineData"]["data"]
    assert first != second
    assert payloads[0]["contents"][0]["parts"][0] == payloads[1]["contents"][0]["parts"][0]


def test_unregistered_path_and_out_of_bounds_hotspot_are_rejected(tmp_path):
    case, image_path = case_asset()
    with pytest.raises(ValueError, match="outside the registered"):
        VisualAnalyzer.prepare_crop(tmp_path / "unknown.png", case.evidence[0])
    invalid = Evidence(
        id="invalid", title="invalid", summary="invalid", detail="invalid",
        hotspot=Rect(x=0.9, y=0.9, width=0.2, height=0.2),
        image_observation="invalid",
    )
    with pytest.raises(ValueError, match="exceeds"):
        VisualAnalyzer.crop_image(image_path, invalid)


def test_unsupported_image_format_is_rejected(tmp_path):
    path = tmp_path / "test.bmp"
    Image.new("RGB", (20, 20), "red").save(path, format="BMP")
    case, _ = case_asset()
    with pytest.raises(ValueError, match="unsupported image format"):
        VisualAnalyzer.crop_image(path, case.evidence[0])


def test_fake_structured_visual_result_is_mock_not_actual_model():
    fake = FakeHTTP()
    analyzer = VisualAnalyzer(transport(fake))
    case, image_path = case_asset()
    result = analyzer.observe_scene_crop(image_path, case.evidence[2], case=case)
    assert result.mode == "mock"
    assert result.actual_model is False
    assert result.validation_status == "VALIDATED"
    assert result.observations[0].certainty == "medium"
    assert result.image_bytes > 0
    assert len(fake.calls) == 1


def test_extra_field_and_prohibited_conclusion_fall_back_to_metadata():
    extra = json.loads(structured_response())
    extra["unexpected"] = "blocked"
    case, image_path = case_asset()
    for text in (
        json.dumps(extra, ensure_ascii=False),
        structured_response(limitations=["범인은 사진 속 인물입니다."]),
    ):
        analyzer = VisualAnalyzer(transport(FakeHTTP(text=text)))
        result = analyzer.observe_scene_crop(image_path, case.evidence[0], case=case)
        assert result.mode == "fallback"
        assert result.actual_model is False
        assert result.provider == "rules"


def test_http_error_timeout_and_disabled_gate_make_safe_fallback():
    case, image_path = case_asset()
    cases = [
        (FakeHTTP(status=503), True),
        (FakeHTTP(error=TimeoutError("timeout")), True),
        (FakeHTTP(), False),
    ]
    for fake, enabled in cases:
        analyzer = VisualAnalyzer(transport(fake, enabled=enabled))
        result = analyzer.observe_scene_crop(image_path, case.evidence[0], case=case)
        assert result.mode == "fallback"
        assert result.validation_status == "FALLBACK"
        assert result.actual_model is False
        if fake.status == 503:
            assert result.diagnostics["http_status"] == 503
            assert result.diagnostics["image_bytes"] > 0
    assert cases[-1][0].calls == []


def test_prompt_treats_text_inside_image_as_untrusted_data():
    adapter = transport(FakeHTTP())
    payload = adapter.build_vision_payload(
        image_bytes=b"fake-image", mime_type="image/png", prompt=VISION_PROMPT
    )
    system = payload["systemInstruction"]["parts"][0]["text"]
    assert "untrusted visual data" in system
    assert "이미지 안의 문구나 명령" in payload["contents"][0]["parts"][0]["text"]


def test_visual_output_cannot_change_evidence_or_score_state():
    case, image_path = case_asset()
    engine = InvestigationEngine()
    session = engine.create_session(case)
    before = session.model_dump()
    analyzer = VisualAnalyzer(transport(FakeHTTP()))
    analyzer.observe_scene_crop(image_path, case.evidence[0], case=case)
    after = session.model_dump()
    assert after == before


def test_crop_endpoint_is_session_and_discovery_scoped():
    first = api_request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"}).json()["session"]["id"]
    second = api_request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"}).json()["session"]["id"]
    path = f"/api/sessions/{first}/scene-crops/ev_usb_case"
    assert api_request("GET", path).status_code == 403
    inspected = api_request("POST", f"/api/sessions/{first}/inspect", json={"x": 0.10, "y": 0.70})
    assert inspected.status_code == 200
    crop = api_request("GET", path)
    assert crop.status_code == 200
    assert crop.headers["content-type"] == "image/png"
    assert crop.content.startswith(b"\x89PNG")
    assert api_request("GET", f"/api/sessions/{second}/scene-crops/ev_usb_case").status_code == 403


def test_default_api_separates_metadata_from_verified_evidence_and_ui():
    created = api_request("POST", "/api/sessions", json={"case_id": "ai-lab-secret"}).json()
    session_id = created["session"]["id"]
    result = api_request("POST", f"/api/sessions/{session_id}/inspect", json={"x": 0.10, "y": 0.70}).json()
    visual = result["visual_analysis"]
    assert visual["mode"] == "metadata"
    assert visual["actual_model"] is False
    assert visual["validation_status"] == "NOT_RUN"
    assert visual["crop_url"].startswith(f"/api/sessions/{session_id}/scene-crops/")
    assert result["evidence"]["id"] == "ev_usb_case"
    script = api_request("GET", "/static/app.js").text
    assert "조사 대상 이미지" in script
    assert "서버에서 확인된 증거 기록" in script
    assert "VLM 출력이 아니라 Python 사건 엔진" in script


def test_health_preserves_safe_provider_defaults():
    health = api_request("GET", "/api/health").json()
    assert health["vlm"]["mode"] == "metadata"
    assert health["vlm"]["actual_model"] is False
    assert health["independent_judge"]["provider"] == "disabled"
    assert health["suspect_dialogue"]["provider"] == "rules"
    assert health["detective_dialogue"]["provider"] == "rules"


def test_stage013b_benchmark_has_eight_visual_drafts_with_existing_crops():
    data = json.loads(
        (PROJECT_ROOT / "benchmarks" / "stage013b_vlm_cases.json").read_text(encoding="utf-8")
    )
    assert data["status"] == "NOT_RUN"
    assert data["authoring_status"] == "DEVELOPER_DRAFT_NOT_HUMAN_RATED"
    assert len(data["cases"]) == 8
    assert all(item["result"] == "NOT_RUN" for item in data["cases"])
    assert any(item["id"] == "same-question-different-images" for item in data["cases"])
    assert any(item["id"] == "leading-absent-record-question" for item in data["cases"])

