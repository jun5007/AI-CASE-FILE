from __future__ import annotations

import os
import re
from threading import RLock

from release_game_app import (
    app,
    game,
    final_case,
    hanbyeol_service,
    v2_transport,
)

from final_persona_v7 import (
    install_final_persona,
)

from hanbyeol_quality_v5 import (
    install_hanbyeol_quality,
)

import judge_prompt_budget_v1 as judge_budget

from judge_quality_v3 import (
    split_sentences,
    addressed_limitations,
)

from grounded_judge_v2 import report_texts


KEY_FILE = os.environ["AI_CASE_QWEN_API_KEY_FILE"]

v2_transport.verify_server()

persona_budget, persona_records = (
    install_final_persona(
        v2_transport,
        KEY_FILE,
    )
)

hanbyeol_transport = install_hanbyeol_quality(
    hanbyeol_service
)

judge_budget.JUDGE_INPUT_BUDGET = 3000


def concise_advice(text):

    sentences = split_sentences(text)

    retained = []
    seen = set()

    for sentence in sentences:

        # Remove unfinished trailing fragments.
        if not sentence.endswith(
            (".", "!", "?", "。")
        ):
            continue

        sentence = re.sub(
            r"^(?:또한|마지막으로|그리고),?\s*",
            "",
            sentence,
        )

        normalized = re.sub(
            r"\s+",
            "",
            sentence,
        )

        if normalized in seen:
            continue

        seen.add(normalized)
        retained.append(sentence)

        if len(retained) >= 3:
            break

    if not retained:

        return (
            "다음 사건에서도 확인된 사실과 "
            "가설을 구분하여 근거를 정리해 보세요."
        )

    return " ".join(retained)


class ReleaseJudgeTransport(
    judge_budget.CompactJudgeTransport
):

    def __init__(self, previous, key_file):

        super().__init__(
            previous,
            key_file,
        )

        self.request_lock = RLock()

    def generate_judge_analysis(
        self,
        invocation,
        prompt,
    ):

        # Serialize Judge calls while the compact
        # transport temporarily wraps the base method.

        with self.request_lock:

            output = super().generate_judge_analysis(
                invocation,
                prompt,
            )

            diagnostics = dict(output.diagnostics)

            advice = concise_advice(
                output.practice_advice
            )

            diagnostics.update({
                "release_judge": True,
                "practice_advice_compacted": (
                    advice != output.practice_advice
                ),
            })

            updates = {
                "practice_advice": advice,
                "diagnostics": diagnostics,
            }

            if output.summary.strip() in {
                "전체 추론 평가",
                "전체 평가",
            }:

                updates["summary"] = (
                    "제출한 증거와 보고서의 "
                    "추론 과정을 비점수 방식으로 "
                    "검토했습니다."
                )

            return output.model_copy(
                update=updates
            )


judge_transport = ReleaseJudgeTransport(
    game.judge_service.transport,
    KEY_FILE,
)

game.judge_service.transport = judge_transport


@app.get("/api/final-release-status")
def final_release_status():

    return {
        "release": "AI-CASE-FILE-3-FINAL",
        "suspect_persona": "v7",
        "suspect_model": v2_transport.model,
        "suspect_prompt_budget": 3400,
        "usb_grounding": "v3",
        "hanbyeol_quality": "v5",
        "judge_quality": "v4-compact-release",
        "judge_input_budget": 3000,
        "context_size": 4096,
        "judge_unscored": True,
        "judge_can_change_score": False,
        "judge_can_change_verdict": False,
        "additional_training": False,
        "frontend": "frontend_release",
    }
