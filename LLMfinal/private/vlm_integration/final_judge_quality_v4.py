from judge_quality_v3 import (
    JudgeQualityTransport,
    addressed_limitations,
    clean_feedback_text,
)

from grounded_judge_v2 import report_texts


class FinalJudgeQualityTransport(
    JudgeQualityTransport
):

    def review_output(self, invocation, output):

        reviewed = super().review_output(
            invocation,
            output,
        )

        addressed = addressed_limitations(
            report_texts(invocation)
        )

        cleaned, removed = clean_feedback_text(
            reviewed.practice_advice,
            addressed,
        )

        if not cleaned.strip():

            cleaned = (
                "다음 사건에서도 확인된 사실과 "
                "가설을 구분하고, 각 결론을 "
                "관련 증거와 연결해 보세요."
            )

        diagnostics = dict(reviewed.diagnostics)

        diagnostics.update({
            "judge_quality_version": "v4",
            "removed_duplicate_practice_advice": (
                len(removed)
            ),
            "practice_advice_reviewed": True,
            "unscored": True,
        })

        return reviewed.model_copy(
            update={
                "practice_advice": cleaned,
                "diagnostics": diagnostics,
            }
        )


def install_final_judge_quality(service):

    transport = FinalJudgeQualityTransport(
        service.transport
    )

    service.transport = transport

    return transport
