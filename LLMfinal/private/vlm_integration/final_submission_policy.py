from __future__ import annotations

import asyncio

from functools import wraps

from fastapi import HTTPException
from fastapi.routing import APIRoute

from ai_case_file.evaluation import (
    ReasoningEvaluator,
)


def submission_error(session, case, request):

    # A completed report is the final attempt.

    if session.investigation_reports:
        return (
            409,
            "이미 최종 수사 보고서를 제출했습니다. "
            "다시 도전하려면 새로운 게임을 시작하세요.",
        )

    if session.solved or session.attempts > 0:
        return (
            409,
            "이미 사건 판정을 진행한 세션입니다.",
        )

    discovered = set(session.discovered_evidence)
    cited = set(request.evidence_ids)

    evidence_by_id = {
        item.id: item
        for item in case.evidence
    }

    suspect_by_id = {
        item.id: item
        for item in case.suspects
    }

    # Preserve the original request validation.

    try:

        ReasoningEvaluator._validate_request(
            request,
            discovered,
            evidence_by_id,
            suspect_by_id,
        )

    except ValueError:

        return (
            400,
            "보고서에 유효하지 않은 용의자 또는 "
            "증거 연결이 포함되어 있습니다.",
        )

    required = set(
        case.solution.required_evidence
    )

    if not required.issubset(discovered):

        return (
            409,
            "아직 조사가 완료되지 않았습니다. "
            "현장 조사를 마친 뒤 보고서를 제출하세요.",
        )

    if not required.issubset(cited):

        return (
            400,
            "최종 보고서에 필요한 발견 증거를 "
            "모두 포함해 주세요.",
        )

    if not request.reasoning.strip():

        return (
            400,
            "결론에 도달한 추리 과정을 작성해 주세요.",
        )

    return None


def install_final_submission_policy(game):

    prefix = "/api/sessions/{session_id}"

    locks = {}

    def route_for(path, method):

        matches = [
            route
            for route in game.app.routes
            if isinstance(route, APIRoute)
            and route.path == path
            and method in route.methods
        ]

        assert len(matches) == 1, path

        return matches[0]

    report_route = route_for(
        prefix + "/report",
        "POST",
    )

    solve_route = route_for(
        prefix + "/solve",
        "POST",
    )

    original_report = report_route.dependant.call
    original_solve = solve_route.dependant.call

    @wraps(original_report)
    async def guarded_report(session_id, request):

        lock = locks.setdefault(
            session_id,
            asyncio.Lock(),
        )

        async with lock:

            session, case = game.session_and_case(
                session_id
            )

            error = submission_error(
                session,
                case,
                request,
            )

            if error is not None:

                status_code, message = error

                raise HTTPException(
                    status_code=status_code,
                    detail=message,
                )

            return await original_report(
                session_id=session_id,
                request=request,
            )

    @wraps(original_solve)
    async def blocked_direct_solve(*args, **kwargs):

        raise HTTPException(
            status_code=403,
            detail=(
                "최종 사건 판정은 수사 보고서 "
                "제출을 통해서만 진행할 수 있습니다."
            ),
        )

    report_route.dependant.call = guarded_report
    solve_route.dependant.call = blocked_direct_solve

    return {
        "final_report_required": True,
        "max_valid_final_submissions": 1,
        "direct_solve_blocked": True,
        "incomplete_report_does_not_consume_attempt": True,
        "same_process_submission_lock": True,
        "original_engine_preserved": True,
        "judge_can_change_verdict": False,
        "judge_can_change_score": False,
    }
