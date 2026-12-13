from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.routing import APIRoute

import visual_detective_game_app as previous

game = previous.game
app = previous.app
roles = previous.roles

FRONTEND = (
    Path(__file__).resolve().parent
    / "frontend_final"
)

files = {
    "/": ("index.html", "text/html"),
    "/static/app.js": ("app.js", "application/javascript"),
    "/static/styles.css": ("styles.css", "text/css"),
}

for filename, media_type in files.values():
    assert (FRONTEND / filename).is_file()


def make_handler(filename, media_type):

    async def handler():
        return FileResponse(
            FRONTEND / filename,
            media_type=media_type,
            headers={"Cache-Control": "no-store"},
        )

    return handler


for path, (filename, media_type) in files.items():

    route = APIRoute(
        path=path,
        endpoint=make_handler(filename, media_type),
        methods=["GET"],
        include_in_schema=False,
    )

    app.router.routes.insert(0, route)


@app.get("/api/final-browser-status")
def final_browser_status():

    return {
        "project": "AI CASE FILE",
        "frontend": "frontend_final",
        "llm": "Qwen3-8B",
        "suspect_lora_configured": True,
        "adaptive_rag_configured": True,
        "vlm_configured": True,
        "visual_detective_configured": True,
        "public_judge_feedback_configured": True,
        "actual_inference_verified_by_this_endpoint": False,
    }
