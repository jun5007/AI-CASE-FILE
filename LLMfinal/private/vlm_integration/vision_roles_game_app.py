import optimized_persona_game_app as previous

from evidence_ocr_transport_v3 import (
    EvidenceOCRTransport,
)

from ai_case_file.vlm import VisualAnalyzer


game = previous.game
app = previous.app
roles = previous.roles

vision_transport = EvidenceOCRTransport(game)

game.vlm = VisualAnalyzer(
    transport=vision_transport,
)


@app.get("/api/vision-improvement-status")
def vision_improvement_status():

    return {
        "model": "Qwen3-VL-2B-Instruct",
        "scene_worker": "v3",
        "object_worker": "v3",
        "record_ocr_worker": "v2",
        "evidence_authority": False,
        "can_unlock_evidence": False,
        "can_affect_verdict": False,
        "persona_optimization": True,
        "memory_improvement": True,
        "additional_training": False,
    }
