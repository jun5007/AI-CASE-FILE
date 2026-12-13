import grounded_judge_game_app as previous

from public_judge_feedback import (
    install_public_judge_feedback,
)

game = previous.game
app = previous.app
roles = previous.roles

install_public_judge_feedback(game)


@app.get("/api/public-judge-status")
def public_judge_status():

    return {
        "judge": "Qwen3-8B",
        "report_grounding": "v2",
        "incomplete_report_feedback": True,
        "publication_mode": "generalized_feedback",
        "raw_hidden_analysis_protected": True,
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
    }
