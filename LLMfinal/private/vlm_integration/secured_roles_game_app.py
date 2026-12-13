import final_roles_game_app as roles

from verdict_security import install_verdict_security

game = roles.game
app = roles.app

security_status = install_verdict_security(game)


@app.get("/api/verdict-security-status")
def verdict_security_status():
    return security_status
