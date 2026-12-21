import asyncio
import hashlib
import re
import json

from pathlib import Path

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from qwen3_vl_transport import Qwen3VLTransport
from resident_vlm_client import VLMRetryableBusyError


def install_scene_api(game, transport=None):

    transport = transport or Qwen3VLTransport()

    cache = {}
    locks = {}

    asset_root = (
        game.PROJECT_ROOT / "static/assets"
    ).resolve()

    @game.app.post(
        "/api/sessions/{session_id}/scene-observation"
    )
    async def scene_observation(session_id: str):

        if not re.fullmatch(
            r"[0-9a-f]{32}", session_id
        ):
            raise HTTPException(
                404, "조사 세션을 찾을 수 없습니다."
            )

        session, case = game.session_and_case(
            session_id
        )

        image_path = (
            game.PROJECT_ROOT
            / case.image.removeprefix("/")
        ).resolve()

        if not image_path.is_relative_to(asset_root):
            raise HTTPException(
                400, "Invalid scene image"
            )

        if not image_path.is_file():
            raise HTTPException(
                404, "Scene image unavailable"
            )

        if image_path.stat().st_size > 10 * 1024**2:
            raise HTTPException(
                400, "Scene image too large"
            )

        image_bytes = image_path.read_bytes()

        mime_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }

        mime_type = mime_types.get(
            image_path.suffix.lower()
        )

        if mime_type is None:
            raise HTTPException(
                400, "Unsupported image format"
            )

        image_hash = hashlib.sha256(
            image_bytes
        ).hexdigest()

        key = (
            session.id,
            case.id,
            image_hash,
        )

        lock = locks.setdefault(
            key, asyncio.Lock()
        )

        async with lock:

            if key in cache:
                return {
                    **cache[key],
                    "cached": True,
                }

            try:
                result = await run_in_threadpool(
                    transport.run_worker,
                    image_bytes,
                    mime_type,
                    "scene",
                )

                output = transport.to_transport_output(
                    result
                )

            except VLMRetryableBusyError:
                return {
                    "status": "OBSERVATION_BUSY",
                    "actual_model": False,
                    "verified_evidence": False,
                    "cached": False,
                    "retryable": True,
                    "message": (
                        "AI 현장 분석 요청이 많습니다. "
                        "잠시 후 다시 시도해 주세요."
                    ),
                }

            except Exception:
                return {
                    "status": "OBSERVATION_UNAVAILABLE",
                    "actual_model": False,
                    "verified_evidence": False,
                    "cached": False,
                    "message": (
                        "AI 현장 분석을 완료하지 못했습니다. "
                        "직접 현장을 조사할 수 있습니다."
                    ),
                }

            payload = {
                "status": "ACCEPTED_UNVERIFIED",
                "session_id": session.id,
                "case_id": case.id,
                "scope": "scene",
                "actual_model": True,
                "verified_evidence": False,
                "can_unlock_evidence": False,
                "can_affect_verdict": False,
                "cached": False,
                "visual_analysis": output.model_dump(
                    mode="json"
                ),
            }

            cache[key] = payload

            return payload

    return {
        "cache": cache,
        "locks": locks,
    }
