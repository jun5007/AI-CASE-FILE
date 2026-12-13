from final_vlm_game_app import (
    app,
    game,
)

from final_submission_policy import (
    install_final_submission_policy,
)

submission_status = install_final_submission_policy(
    game
)


@app.get("/api/final-submission-status")
def final_submission_status():

    return submission_status
