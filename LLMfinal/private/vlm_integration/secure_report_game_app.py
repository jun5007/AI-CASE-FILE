import scene_final_game_app as previous

from report_security_v2 import install_report_security

game = previous.game
app = previous.app
roles = previous.roles

report_security = install_report_security(game)


@app.get("/api/report-security-status")
def report_security_status():

    return {
        **report_security,
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "truth_timeline_security_preserved": True,
    }
