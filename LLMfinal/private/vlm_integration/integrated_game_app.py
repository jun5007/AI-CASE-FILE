import os

from pathlib import Path

from fastapi.responses import FileResponse

from evidence_ocr_transport import EvidenceOCRTransport
from scene_observation_api import install_scene_api

from ai_case_file.vlm import VisualAnalyzer


BASE = Path(__file__).resolve().parent
FRONTEND = BASE / "frontend"

if os.environ.get("AI_CASE_SESSION_PERSISTENCE_ENABLED") != "1":
    raise RuntimeError("Isolated persistence required")

session_dir = Path(
    os.environ["AI_CASE_SESSION_PERSISTENCE_DIR"]
).resolve()

if not session_dir.is_relative_to(BASE):
    raise RuntimeError("Invalid test session directory")

if session_dir.parent.parent != BASE:
    raise RuntimeError("Invalid session directory structure")

if not session_dir.parent.name.startswith("browser_test_"):
    raise RuntimeError("Invalid browser test directory")

if session_dir.name != "sessions":
    raise RuntimeError("Invalid session storage name")

import ai_case_file.main as game


transport = EvidenceOCRTransport(game)

game.vlm = VisualAnalyzer(
    transport=transport
)

scene_state = install_scene_api(
    game,
    transport=transport,
)

app = game.app

# Replace only the frontend routes in this process.
# Original static assets remain available.

@app.get("/", include_in_schema=False)
def isolated_index():
    return FileResponse(
        FRONTEND / "index.html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/static/app.js", include_in_schema=False)
def isolated_javascript():
    return FileResponse(
        FRONTEND / "app.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/static/styles.css", include_in_schema=False)
def isolated_styles():
    return FileResponse(
        FRONTEND / "styles.css",
        media_type="text/css",
        headers={"Cache-Control": "no-store"},
    )


# Place the three isolated routes before the original
# index route and StaticFiles mount.

new_routes = app.router.routes[-3:]

app.router.routes[:] = (
    new_routes + app.router.routes[:-3]
)
