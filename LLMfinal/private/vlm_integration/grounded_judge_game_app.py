import secure_report_game_app as previous

from grounded_judge_v2 import (
    GroundedJudgeTransport,
    GroundedJudgeService,
)


game = previous.game
app = previous.app
roles = previous.roles

judge_transport = GroundedJudgeTransport(
    roles.judge_transport
)

judge_service = GroundedJudgeService(
    transport=judge_transport
)

judge_service.configured_provider = "local_qwen"

game.judge_service = judge_service


@app.get("/api/grounded-judge-status")
def grounded_judge_status():

    return {
        "model": judge_transport.model,
        "provider": judge_transport.provider,
        "report_grounding": "v2",
        "adapter_scale": 0.0,
        "exact_excerpt_validation": True,
        "cautious_claim_protection": True,
        "injection_detection": True,
        "verified_structure_strengths": True,
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "unscored": True,
    }
