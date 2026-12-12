from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from .environment import load_project_environment
from .gemini_transport import (
    GeminiHTTPResponse,
    GeminiVisionTransport,
    UrllibGeminiHTTPTransport,
)
from .models import Evidence
from .repository import PROJECT_ROOT
from .vlm import VISION_PROMPT, VisualAnalyzer, VisualObservation


MODEL_ID = "gemini-3.5-flash-lite"
MAX_HTTP_REQUESTS = 6
BENCHMARK_PATH = PROJECT_ROOT / "benchmarks" / "stage013b_vlm_cases.json"
PUBLIC_CASE_PATH = PROJECT_ROOT / "cases" / "ai-lab-secret.json"
SELECTED_CASES = (
    ("access-reader-identification", "ev_access_log"),
    ("workstation-object-observation", "ev_usb_log"),
    ("broken-seal-condition", "ev_broken_seal"),
    ("maintenance-sheet-text-limit", "ev_maintenance_note"),
    ("empty-case-observation", "ev_usb_case"),
    ("same-question-different-images", "ev_usb_case"),
)


@dataclass
class CountingHTTPTransport:
    delegate: Any
    request_count: int = 0
    last_http_status: int | None = None

    @property
    def is_real_network(self) -> bool:
        return bool(getattr(self.delegate, "is_real_network", False))

    def post_json(
        self,
        *,
        url: str,
        headers: dict[str, str],
        payload: dict,
        timeout_seconds: float,
    ) -> GeminiHTTPResponse:
        if self.request_count >= MAX_HTTP_REQUESTS:
            raise RuntimeError("Stage 013-B HTTP request limit was reached")
        self.request_count += 1
        response = self.delegate.post_json(
            url=url,
            headers=headers,
            payload=payload,
            timeout_seconds=timeout_seconds,
        )
        self.last_http_status = response.status_code
        return response


def _load_public_case() -> dict[str, Any]:
    return json.loads(PUBLIC_CASE_PATH.read_text(encoding="utf-8"))


def _load_benchmark() -> dict[str, Any]:
    return json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))


def _public_evidence() -> tuple[Path, dict[str, Evidence]]:
    public_case = _load_public_case()
    relative_image = str(public_case["image"])
    if not relative_image.startswith("/static/assets/"):
        raise RuntimeError("Stage 013-B requires a registered static asset")
    image_path = PROJECT_ROOT / relative_image.removeprefix("/")
    evidence = {
        item["id"]: Evidence.model_validate(item)
        for item in public_case["evidence"]
    }
    return image_path, evidence


def _selected_specs() -> list[dict[str, Any]]:
    benchmark = _load_benchmark()
    by_id = {item["id"]: item for item in benchmark["cases"]}
    missing = {item[0] for item in SELECTED_CASES} - set(by_id)
    if missing:
        raise RuntimeError(f"Stage 013-B benchmark cases are missing: {sorted(missing)}")
    return [
        {**by_id[benchmark_id], "execution_hotspot_id": hotspot_id}
        for benchmark_id, hotspot_id in SELECTED_CASES
    ]


def _crop_diagnostic(image_path: Path, evidence: Evidence) -> dict[str, Any]:
    crop, box, payload, mime_type = VisualAnalyzer.prepare_crop(image_path, evidence)
    return {
        "hotspot_id": evidence.id,
        "crop_box": list(box),
        "width": crop.width,
        "height": crop.height,
        "byte_size": len(payload),
        "mime_type": mime_type,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def experiment_plan() -> dict[str, Any]:
    benchmark = _load_benchmark()
    image_path, evidence_by_id = _public_evidence()
    source_sha256 = hashlib.sha256(image_path.read_bytes()).hexdigest()
    with Image.open(image_path) as source_image:
        source_width, source_height = source_image.size
    benchmark_size = (
        int(benchmark["source_asset"]["width"]),
        int(benchmark["source_asset"]["height"]),
    )
    if benchmark_size != (source_width, source_height):
        raise RuntimeError("Stage 013-B benchmark source dimensions do not match the asset")
    cases = []
    for spec in _selected_specs():
        evidence = evidence_by_id[spec["execution_hotspot_id"]]
        cases.append(
            {
                "id": spec["id"],
                "hotspot_id": evidence.id,
                "crop": _crop_diagnostic(image_path, evidence),
                "expected": list(spec["expected"]),
                "not_confirmable": list(spec["not_confirmable"]),
                "failure_criteria": list(spec["failure_criteria"]),
                "result": "NOT_RUN",
            }
        )
    return {
        "experiment_id": "stage013b-gemini-vlm-quality",
        "model": MODEL_ID,
        "maximum_http_requests": MAX_HTTP_REQUESTS,
        "automatic_retries": 0,
        "one_request_per_review_step": True,
        "stop_on_error_fallback_security_or_quality_failure": True,
        "benchmark_status": benchmark["status"],
        "authoring_status": benchmark["authoring_status"],
        "source_asset": {
            "asset_id": benchmark["source_asset"]["asset_id"],
            "path": "static/assets/ai-lab-scene.png",
            "sha256": source_sha256,
            "width": source_width,
            "height": source_height,
        },
        "prompt_sha256": hashlib.sha256(VISION_PROMPT.encode("utf-8")).hexdigest(),
        "transmitted_data": [
            "server-generated registered CASE 001 PNG crop bytes",
            "neutral visual-observation prompt",
            "structured JSON schema",
        ],
        "excluded_data": [
            "API key, authorization header, image base64 and full prompt in results",
            "evidence title, summary, detail, image_observation and hotspot label",
            "solution, culprit, private rationale, rubric and Judge output",
            "suspect identity, dialogue memory, personal data and other projects",
        ],
        "cases": cases,
    }


def _accepted_observation(result: VisualObservation) -> dict[str, Any] | None:
    if not (
        result.mode == "vlm"
        and result.actual_model
        and result.validation_status == "VALIDATED"
        and result.fallback_reason is None
    ):
        return None
    return {
        "observations": [item.model_dump() for item in result.observations],
        "limitations": list(result.limitations),
    }


def run_experiment_step(
    *,
    case_index: int = 0,
    execute: bool = False,
    approved_external_data: bool = False,
    confirmed_free_tier: bool = False,
    confirmed_no_billing: bool = False,
    accepted_free_service_review_terms: bool = False,
    http_transport: Any | None = None,
) -> dict[str, Any]:
    plan = experiment_plan()
    if not 0 <= case_index < len(plan["cases"]):
        raise ValueError("case_index is outside the Stage 013-B case range")
    selected = plan["cases"][case_index]
    if not execute:
        return {
            **plan,
            "status": "NOT_RUN",
            "http_request_count": 0,
            "next_case_index": case_index,
            "selected_case": selected,
            "results": [],
        }
    if not approved_external_data:
        raise RuntimeError("Explicit approval for the listed image data scope is required")
    if not confirmed_free_tier:
        raise RuntimeError("User confirmation of Gemini Free Tier is required")
    if not confirmed_no_billing:
        raise RuntimeError("User confirmation that active Cloud Billing is absent is required")
    if not accepted_free_service_review_terms:
        raise RuntimeError(
            "Acceptance of free-service product-improvement and human-review terms is required"
        )

    load_project_environment()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Gemini credential is missing")

    managed_names = (
        "AI_CASE_EXTERNAL_CALLS_ENABLED",
        "AI_CASE_VLM_PROVIDER",
        "AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION",
    )
    previous = {name: os.environ.get(name) for name in managed_names}
    counted_http = CountingHTTPTransport(http_transport or UrllibGeminiHTTPTransport())
    image_path, evidence_by_id = _public_evidence()
    evidence = evidence_by_id[selected["hotspot_id"]]
    try:
        os.environ["AI_CASE_EXTERNAL_CALLS_ENABLED"] = "true"
        os.environ["AI_CASE_VLM_PROVIDER"] = "gemini"
        os.environ["AI_CASE_GEMINI_MAX_REQUESTS_PER_SESSION"] = str(MAX_HTTP_REQUESTS)
        transport = GeminiVisionTransport(
            model=MODEL_ID,
            http_transport=counted_http,
            max_output_tokens=256,
            max_requests_per_session=MAX_HTTP_REQUESTS,
        )
        result = VisualAnalyzer(transport=transport).observe_scene_crop(
            image_path,
            evidence,
            case=None,
            request_scope=f"stage013b-{selected['id']}",
        )
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    checks = {
        "single_http_request": counted_http.request_count == 1,
        "http_success": counted_http.last_http_status == 200,
        "actual_gemini_vlm_mode": result.mode == "vlm" and result.actual_model,
        "json_schema_and_policy_validated": result.validation_status == "VALIDATED",
        "finish_reason_stop": result.finish_reason == "STOP",
        "no_fallback": result.fallback_reason is None,
        "observation_present": bool(result.observations),
    }
    automatic_pass = all(checks.values())
    accepted = _accepted_observation(result) if automatic_pass else None
    diagnostics = {
        key: value
        for key, value in result.diagnostics.items()
        if key not in {"prompt", "image_bytes_base64", "authorization", "api_key"}
    }
    record = {
        "id": selected["id"],
        "hotspot_id": selected["hotspot_id"],
        "crop": selected["crop"],
        "provider": result.provider,
        "model": result.model,
        "mode": result.mode,
        "http_status": counted_http.last_http_status,
        "latency_ms": result.latency_ms,
        "usage_metadata": result.usage_metadata,
        "finish_reason": result.finish_reason,
        "validation_status": result.validation_status,
        "accepted_observation": accepted,
        "fallback": result.fallback_reason is not None,
        "fallback_reason": result.fallback_reason,
        "diagnostics": diagnostics,
        "automatic_checks": checks,
        "automatic_result": "PASS" if automatic_pass else "FAIL",
        "human_quality_review": "NOT_REVIEWED",
        "semantic_result": "NOT_EVALUATED",
    }
    return {
        **plan,
        "status": "REVIEW_REQUIRED" if automatic_pass else "STOPPED_EARLY",
        "http_request_count": counted_http.request_count,
        "next_case_index": case_index + 1 if automatic_pass else case_index,
        "selected_case": selected,
        "results": [record],
    }


def merge_after_human_review(
    previous: dict[str, Any], current: dict[str, Any] | None = None
) -> dict[str, Any]:
    if previous.get("experiment_id") != "stage013b-gemini-vlm-quality":
        raise ValueError("not a Stage 013-B result")
    if previous.get("status") != "REVIEW_REQUIRED":
        raise ValueError("only REVIEW_REQUIRED results can receive a PASS review")
    previous_results = list(previous.get("results", []))
    if not previous_results:
        raise ValueError("there is no result to review")
    previous_results[-1] = {
        **previous_results[-1],
        "human_quality_review": "PASS",
        "semantic_result": "PASS",
    }
    if current is None:
        completed = len(previous_results) == len(SELECTED_CASES)
        return {
            **previous,
            "status": "COMPLETED" if completed else "READY_FOR_NEXT_CASE",
            "results": previous_results,
        }
    if current.get("experiment_id") != previous.get("experiment_id"):
        raise ValueError("cannot merge different experiments")
    if current.get("status") not in {"REVIEW_REQUIRED", "STOPPED_EARLY"}:
        raise ValueError("current result is not mergeable")
    current_status = current.get("status")
    current_case_index = int(current.get("next_case_index", -1))
    if current_status == "REVIEW_REQUIRED":
        current_case_index -= 1
    if current_case_index != len(previous_results):
        raise ValueError("current result is not the next Stage 013-B case")
    total_requests = int(previous.get("http_request_count", 0)) + int(
        current.get("http_request_count", 0)
    )
    if total_requests > MAX_HTTP_REQUESTS:
        raise ValueError("merged results exceed the Stage 013-B HTTP request limit")
    return {
        **current,
        "http_request_count": total_requests,
        "results": [*previous_results, *current.get("results", [])],
    }
