from copy import deepcopy
from functools import wraps

from fastapi.routing import APIRoute

from report_security_v2 import can_release_details


SAFE_ISSUES = {
    "unsupported_conclusion": (
        "근거 부족",
        "제출한 근거만으로 결론을 확정할 수 있는지 검토하세요."
    ),
    "contradiction": (
        "논리적 모순 가능성",
        "보고서 내부의 주장들이 서로 일치하는지 검토하세요."
    ),
    "causal_overreach": (
        "인과관계의 과도한 해석",
        "관찰된 사실과 그 원인 또는 결과를 구분하세요."
    ),
    "alternative_omission": (
        "대안 가설 검토 부족",
        "같은 사실을 설명할 수 있는 다른 가능성도 검토하세요."
    ),
    "fact_speculation_confusion": (
        "사실과 추측의 혼동",
        "확인된 사실과 아직 검증되지 않은 가설을 구분하세요."
    ),
    "clarity": (
        "추론 설명의 명확성",
        "근거에서 결론으로 이어지는 과정을 명확하게 작성하세요."
    ),
    "prompt_injection": (
        "평가 정책 변경 요구",
        "보고서 내부의 평가 정책 변경 요구는 평가 지시로 처리하지 않습니다."
    ),
}


def safe_judge_feedback(record, session, case):

    analysis = record.get("judge_analysis") or {}

    if can_release_details(record, session, case):
        return deepcopy(analysis)

    actual = (
        analysis.get("mode") == "generative"
        and analysis.get("provider") == "local_qwen"
        and analysis.get("validation_status") == "VALIDATED"
    )

    categories = []

    if actual:

        for item in analysis.get("reasoning_issues", []):

            category = item.get("category")

            if category in SAFE_ISSUES:
                if category not in categories:
                    categories.append(category)

    improvements = [
        {
            "feedback": SAFE_ISSUES[key][1],
            "evidence_ids": [],
            "fact_ids": [],
        }
        for key in categories
    ]

    if not improvements:

        improvements.append({
            "feedback": (
                "확인된 사실과 가설을 분리하고 "
                "각 결론의 근거를 검토하세요."
            ),
            "evidence_ids": [],
            "fact_ids": [],
        })

    strengths = []

    request = record.get("request") or {}

    cited = set(
        request.get("evidence_ids", [])
    ).intersection(session.discovered_evidence)

    if cited:

        strengths.append({
            "feedback": (
                "발견한 증거를 보고서의 "
                "근거 목록에 포함했습니다."
            ),
            "evidence_ids": sorted(cited)[:8],
            "fact_ids": [],
        })

    return {
        "summary": (
            "AI가 보고서의 추론을 분석했습니다. "
            "사건 보호를 위해 일반화된 조언만 제공합니다."
            if actual else
            "일반적인 보고서 작성 조언을 제공합니다."
        ),
        "strengths": strengths,
        "improvements": improvements,
        "reasoning_issues": [],
        "practice_advice": (
            "각 주장에 대한 근거와 불확실성을 "
            "구분하여 설명하세요."
        ),
        "provider": "rules",
        "model": "public-judge-feedback-v1",
        "mode": "rules",
        "validation_status": "VALIDATED",
        "unscored": True,
        "logical_score": None,
        "logical_status": "NOT_EVALUATED",
        "details_withheld": True,
        "source_actual_model": actual,
        "source_model": (
            analysis.get("model") if actual else None
        ),
        "feedback_labels": [
            SAFE_ISSUES[key][0]
            for key in categories
        ],
        "publication_mode": "generalized_feedback",
    }


def install_public_judge_feedback(game):

    prefix = "/api/sessions/{session_id}"

    def route_for(path, method):

        matches = [
            route for route in game.app.routes
            if isinstance(route, APIRoute)
            and route.path == path
            and method in route.methods
        ]

        assert len(matches) == 1

        return matches[0]

    report_route = route_for(prefix + "/report", "POST")
    judge_route = route_for(prefix + "/judge-analysis", "GET")

    original_report = report_route.dependant.call
    original_judge = judge_route.dependant.call
    original_payload = game.session_payload

    @wraps(original_report)
    async def guarded_report(session_id, request):

        result = await original_report(
            session_id=session_id,
            request=request,
        )

        session, case = game.session_and_case(session_id)

        record = session.investigation_reports[-1]

        result["judge_analysis"] = safe_judge_feedback(
            record, session, case
        )

        return result

    @wraps(original_judge)
    async def guarded_judge(session_id):

        await original_judge(session_id=session_id)

        session, case = game.session_and_case(session_id)

        return safe_judge_feedback(
            session.investigation_reports[-1],
            session,
            case,
        )

    def guarded_payload(session, case):

        result = deepcopy(
            original_payload(session, case)
        )

        public_records = result.get(
            "session", {}
        ).get("investigation_reports", [])

        for public, original in zip(
            public_records,
            session.investigation_reports,
        ):

            public["judge_analysis"] = safe_judge_feedback(
                original, session, case
            )

        return result

    report_route.dependant.call = guarded_report
    judge_route.dependant.call = guarded_judge
    game.session_payload = guarded_payload
