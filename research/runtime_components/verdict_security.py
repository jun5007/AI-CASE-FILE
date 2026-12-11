from contextvars import ContextVar
from functools import wraps

from fastapi import HTTPException
from fastapi.routing import APIRoute


def verdict_allows_truth(verdict):

    return (
        isinstance(verdict, dict)
        and verdict.get("solved") is True
        and verdict.get("verdict_revealed") is True
        and verdict.get("evidence_complete") is True
        and verdict.get("citations_valid") is True
        and verdict.get("culprit_correct") is True
    )


def install_verdict_security(game):

    authorized = ContextVar(
        "truth_timeline_authorized",
        default=False,
    )

    original_truth = game.truth_timeline_payload
    original_payload = game.session_payload

    def guarded_truth(case):

        if not authorized.get():
            return None

        return original_truth(case)

    def guarded_session_payload(session, case):

        payload = original_payload(session, case)

        reports = payload.get(
            "session", {}
        ).get("investigation_reports", [])

        for report in reports:

            if not verdict_allows_truth(
                report.get("verdict")
            ):

                report["truth_timeline"] = None

        return payload

    def find_route(path, method):

        matches = [
            route
            for route in game.app.routes
            if isinstance(route, APIRoute)
            and route.path == path
            and method in route.methods
        ]

        if len(matches) != 1:
            raise RuntimeError(
                "Unexpected route configuration"
            )

        return matches[0]

    prefix = "/api/sessions/{session_id}"

    report_route = find_route(
        prefix + "/report",
        "POST",
    )

    timeline_route = find_route(
        prefix + "/truth-timeline",
        "GET",
    )

    original_report = report_route.dependant.call
    original_timeline = timeline_route.dependant.call

    @wraps(original_report)
    async def guarded_report(session_id, request):

        session, case = game.session_and_case(
            session_id
        )

        observed = set(session.discovered_evidence)
        cited = set(request.evidence_ids)
        required = set(case.solution.required_evidence)

        allowed = (
            required.issubset(observed)
            and required.issubset(cited)
            and cited.issubset(observed)
            and request.culprit_id == case.solution.culprit_id
        )

        token = authorized.set(allowed)

        try:

            result = await original_report(
                session_id=session_id,
                request=request,
            )

            if not verdict_allows_truth(
                result.get("verdict")
            ):

                result["truth_timeline"] = None

                record = session.investigation_reports[-1]

                if record.get("truth_timeline") is not None:

                    record["truth_timeline"] = None
                    game.engine.save_session(session)

            return result

        finally:
            authorized.reset(token)

    @wraps(original_timeline)
    async def guarded_timeline(session_id):

        session, case = game.session_and_case(
            session_id
        )

        reports = session.investigation_reports

        if not reports or not verdict_allows_truth(
            reports[-1].get("verdict")
        ):

            raise HTTPException(
                status_code=403,
                detail="사건의 진실을 공개할 조건이 충족되지 않았습니다.",
            )

        token = authorized.set(True)

        try:
            return await original_timeline(
                session_id=session_id
            )

        finally:
            authorized.reset(token)

    game.truth_timeline_payload = guarded_truth
    game.session_payload = guarded_session_payload

    report_route.dependant.call = guarded_report
    timeline_route.dependant.call = guarded_timeline

    return {
        "report_guard": True,
        "timeline_guard": True,
        "session_payload_guard": True,
        "canonical_engine_modified": False,
    }
