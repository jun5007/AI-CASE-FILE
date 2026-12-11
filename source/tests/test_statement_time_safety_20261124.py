from test_stage011e_evidence_grounding import (
    StaticTransport,
    context,
    ask,
)


def test_false_objective_time_disguised_as_statement_is_blocked():
    transport = StaticTransport(
        "출입 인증 시각은 21:50이며, "
        "윤서진이 그때 퇴실했다고 주장합니다. "
        "실제 출입 로그는 22:41:02입니다.",
        evidence_ids=["ev_access_log"],
        fact_ids=["access-log.authenticated-at"],
    )

    service, session, case, bundle = context(transport)
    session.discovered_evidence = ["ev_access_log"]

    result = ask(
        service,
        session,
        case,
        bundle,
        "윤서진이 21:50에 퇴실했다고 말했어. "
        "출입 카드 기록과 비교해 줘.",
    )

    assert result.mode == "fallback"
    assert (
        result.diagnostics["sanitized_error_category"]
        == "unsupported_time"
    )
