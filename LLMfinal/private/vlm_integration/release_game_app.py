from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.routing import APIRoute

from final_explanation_game_app import (
    app,
    game,
    final_case,
    submission_status,
)

from final_vlm_game_app import (
    scene_v4_transport,
)

from story_v2_game_app import (
    suspect_service,
    v2_transport,
)

from hanbyeol_safe_game_app import (
    hanbyeol_service,
)

import final_integrated_game_app as integration


BASE = Path(__file__).resolve().parent

FRONTEND = BASE / "frontend_release"

files = {
    "/": ("index.html", "text/html"),
    "/static/app.js": (
        "app.js",
        "application/javascript",
    ),
    "/static/styles.css": (
        "styles.css",
        "text/css",
    ),
}

for filename, media_type in files.values():

    assert (FRONTEND / filename).is_file()


def make_handler(filename, media_type):

    async def handler():

        return FileResponse(
            FRONTEND / filename,
            media_type=media_type,
            headers={
                "Cache-Control": "no-store",
            },
        )

    return handler


# Register release frontend before previous
# frontend routes and static mounts.

for path, (filename, media_type) in files.items():

    route = APIRoute(
        path=path,
        endpoint=make_handler(
            filename,
            media_type,
        ),
        methods=["GET"],
        include_in_schema=False,
    )

    app.router.routes.insert(0, route)


assert game.suspect_dialogue is suspect_service
assert game.detective_dialogue is hanbyeol_service


@app.get("/api/release-status")
def release_status():

    return {
        "project": "AI CASE FILE 3",
        "frontend": "frontend_release",
        "story_version": "2.0",
        "explanation_version": "3.0",
        "suspect_model": "Qwen3-8B",
        "suspect_adapter": "persona-lora-v2",
        "detective_support_version": "v3",
        "detective_safety_version": "v4",
        "embedding_model": "Qwen3-Embedding-0.6B",
        "retrieval": "adaptive_rag",
        "scene_worker": "v4",
        "object_worker": "v3",
        "record_ocr_worker": "v2",
        "verified_score_max": 70,
        "logical_score": None,
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "submission_policy": submission_status,
        "actual_inference_verified_by_endpoint": False,
    }
