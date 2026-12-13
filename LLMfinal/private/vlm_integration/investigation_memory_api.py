import re
import logging

from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool

from investigation_memory import InvestigationMemory


logger = logging.getLogger(__name__)


def install_investigation_memory(game, directory):

    store = InvestigationMemory(directory)

    paths = {
        "/api/sessions/{session_id}/inspect": "evidence",
        "/api/sessions/{session_id}/scene-observation": "scene",
    }

    routes = {}

    for path, scope in paths.items():

        matches = [
            route for route in game.app.router.routes
            if isinstance(route, APIRoute)
            and route.path == path
            and "POST" in route.methods
        ]

        if len(matches) != 1:
            raise RuntimeError(
                "Expected exactly one route: " + path
            )

        routes[scope] = matches[0]

    async def save_observation(
        session_id, scope, result
    ):

        if not isinstance(result, dict):
            return result

        visual = result.get("visual_analysis")

        if not isinstance(visual, dict):
            return result

        visual = dict(visual)

        if scope == "scene":

            if (
                result.get("status")
                != "ACCEPTED_UNVERIFIED"
            ):
                return result

            visual["actual_model"] = (
                result.get("actual_model") is True
            )

            evidence_id = None

        else:

            evidence = result.get("evidence")

            if not isinstance(evidence, dict):
                return result

            evidence_id = evidence.get("id")

        if visual.get("actual_model") is not True:
            return result

        try:
            session, case = game.session_and_case(
                session_id
            )

            record = await run_in_threadpool(
                lambda: store.add(
                    session=session,
                    scope=scope,
                    visual=visual,
                    evidence_id=evidence_id,
                )
            )

        except Exception:
            logger.warning(
                "Investigation observation storage failed"
            )

            return {
                **result,
                "memory_saved": False,
            }

        return {
            **result,
            "memory_saved": True,
            "memory_record_id": record["record_id"],
        }

    original_inspect = (
        routes["evidence"].endpoint
    )

    original_scene = (
        routes["scene"].endpoint
    )

    async def inspect_with_memory(
        session_id: str,
        request: game.InspectRequest,
    ):

        if not re.fullmatch(
            r"[0-9a-f]{32}", session_id
        ):
            raise HTTPException(
                404, "조사 세션을 찾을 수 없습니다."
            )

        result = await original_inspect(
            session_id, request
        )

        return await save_observation(
            session_id,
            "evidence",
            result,
        )

    async def scene_with_memory(
        session_id: str
    ):

        result = await original_scene(
            session_id
        )

        return await save_observation(
            session_id,
            "scene",
            result,
        )

    replacements = [
        (
            routes["evidence"],
            inspect_with_memory,
        ),
        (
            routes["scene"],
            scene_with_memory,
        ),
    ]

    for route, endpoint in replacements:

        index = game.app.router.routes.index(route)

        replacement = APIRoute(
            path=route.path,
            endpoint=endpoint,
            methods=["POST"],
            name=route.name,
        )

        game.app.router.routes[index] = replacement

    @game.app.get(
        "/api/sessions/{session_id}/investigation-memory"
    )
    async def investigation_memory(session_id: str):

        if not re.fullmatch(
            r"[0-9a-f]{32}", session_id
        ):
            raise HTTPException(
                404, "조사 세션을 찾을 수 없습니다."
            )

        session, case = game.session_and_case(
            session_id
        )

        records = await run_in_threadpool(
            store.load, session
        )

        return {
            "session_id": session.id,
            "case_id": session.case_id,
            "record_count": len(records),
            "records": records,
            "verified_evidence": False,
        }

    return store
