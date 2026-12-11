from copy import deepcopy
from functools import wraps

from fastapi.routing import APIRoute
from verdict_security import verdict_allows_truth


def can_release_details(record, session, case):

    all_evidence = {
        item.id for item in case.evidence
    }

    return (
        verdict_allows_truth(record.get("verdict"))
        and all_evidence.issubset(
            session.discovered_evidence
        )
    )


def protected_evaluation(record, session, case):

    evaluation = record.get("evaluation") or {}

    request = record.get("request") or {}

    allowed = set(
        request.get("evidence_ids", [])
    ).intersection(session.discovered_evidence)

    confirmed = [
        {"id": item.id, "title": item.title}
        for item in case.evidence
        if item.id in allowed
    ]

    categories = {}

    for name, maximum in (
        ("evidence_identification", 25),
        ("contradiction_detection", 25),
        ("logical_reasoning", 30),
        ("alternative_review", 20),
    ):

        categories[name] = {
            "status": "DEFERRED",
            "score": None,
            "max_score": maximum,
            "findings": [],
            "limitation": "사건 해결 후 세부 평가를 공개합니다.",
        }

    return {
        "verified_score": None,
        "verified_max": 70,
        "overall_score": None,
        "overall_max": 100,
        "pending_points": 30,
        "categories": categories,
        "confirmed_evidence": confirmed,
        "confirmed_evidence_relations": [],
        "claim_assessments": [],
        "confirmed_contradictions": [],
        "unsupported_claims": [],
        "unreviewed_alternatives": [],
        "next_steps": [
            "발견한 증거와 자신의 주장을 구분해 검토하세요."
        ],
        "evaluator": evaluation.get(
            "evaluator", "python-rubric-v1"
        ),
        "mode": "deterministic",
        "details_withheld": True,
    }


def protected_feedback():

    return {
        "core_claims": [],
        "grounded_points": [],
        "unsupported_claims": [],
        "fact_speculation_issues": [],
        "alternative_questions": [],
        "improvement_questions": [
            "자신의 결론을 지지하는 증거와 그 한계를 구분하세요.",
            "확인된 사실과 추측을 분리해 설명하세요.",
        ],
        "provider": "rules",
        "model": "public-report-security-v2",
        "mode": "rules",
        "validation_status": "VALIDATED",
        "experimental": True,
        "logical_score": None,
        "logical_status": "NOT_EVALUATED",
        "details_withheld": True,
    }


def protected_judge():

    return {
        "summary": "세부 AI 분석의 공개 조건이 충족되지 않았습니다.",
        "strengths": [],
        "improvements": [],
        "reasoning_issues": [],
        "practice_advice": (
            "제출한 근거와 결론의 연결을 다시 검토하세요."
        ),
        "provider": "rules",
        "model": "public-report-security-v2",
        "mode": "disabled",
        "validation_status": "NOT_RUN",
        "unscored": True,
        "logical_score": None,
        "logical_status": "NOT_EVALUATED",
        "details_withheld": True,
    }


def protected_verdict(verdict):

    return {
        key: verdict.get(key)
        for key in (
            "solved",
            "verdict_revealed",
            "culprit_correct",
            "evidence_complete",
            "citations_valid",
            "missing_evidence_count",
            "message",
        )
    } | {
        "missing_evidence": [],
        "invalid_citations": [],
        "rationale": None,
    }


def public_report(record, session, case):

    if can_release_details(record, session, case):
        return deepcopy(record)

    result = {
        key: deepcopy(record[key])
        for key in (
            "id",
            "report_id",
            "submitted_at",
            "request",
        )
        if key in record
    }

    result.update({
        "verdict": protected_verdict(
            record.get("verdict") or {}
        ),
        "evaluation": protected_evaluation(
            record, session, case
        ),
        "feedback": protected_feedback(),
        "judge_analysis": protected_judge(),
        "truth_timeline": None,
        "details_withheld": True,
    })

    return result


def install_report_security(game):

    prefix = "/api/sessions/{session_id}"

    def route_for(path, method):

        matches = [
            route for route in game.app.routes
            if isinstance(route, APIRoute)
            and route.path == path
            and method in route.methods
        ]

        assert len(matches) == 1, path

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

        if can_release_details(record, session, case):
            return result

        return public_report(
            {
                **result,
                "request": record["request"],
            },
            session,
            case,
        )

    @wraps(original_judge)
    async def guarded_judge(session_id):

        session, case = game.session_and_case(session_id)

        result = await original_judge(
            session_id=session_id
        )

        if can_release_details(
            session.investigation_reports[-1],
            session,
            case,
        ):
            return result

        return protected_judge()

    def guarded_payload(session, case):

        result = deepcopy(
            original_payload(session, case)
        )

        session_data = result.get("session", {})

        session_data["investigation_reports"] = [
            public_report(record, session, case)
            for record in session.investigation_reports
        ]

        return result

    report_route.dependant.call = guarded_report
    judge_route.dependant.call = guarded_judge
    game.session_payload = guarded_payload

    return {
        "report_guard": True,
        "judge_guard": True,
        "session_guard": True,
        "internal_scores_preserved": True,
    }
