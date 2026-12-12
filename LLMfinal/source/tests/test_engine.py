from ai_case_file.engine import InvestigationEngine
from ai_case_file.repository import load_case


def test_evidence_can_be_collected_in_any_order():
    from ai_case_file.engine import InvestigationEngine
    from ai_case_file.repository import load_case

    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()

    for evidence in case.evidence:
        session = engine.create_session(case)
        point = None

        for ix in range(1, 20):
            for iy in range(1, 20):
                x = evidence.hotspot.x + evidence.hotspot.width * ix / 20
                y = evidence.hotspot.y + evidence.hotspot.height * iy / 20
                matches = [
                    item for item in case.evidence
                    if item.hotspot.contains(x, y)
                ]
                if matches:
                    chosen = min(
                        matches,
                        key=lambda item: (
                            item.hotspot.width * item.hotspot.height
                        ),
                    )
                    if chosen.id == evidence.id:
                        point = (x, y)
                        break
            if point is not None:
                break

        assert point is not None, evidence.id

        result = engine.inspect(session, case, *point)
        assert result["found"] is True
        assert result["locked"] is False
        assert result["new"] is True
        assert result["evidence"]["id"] == evidence.id
        assert session.discovered_evidence == [evidence.id]

        repeated = engine.inspect(session, case, *point)
        assert repeated["new"] is False
        assert session.discovered_evidence == [evidence.id]



def test_evidence_chain_and_rule_based_solution():
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)
    coordinates = [
        (0.10, 0.70),  # USB case
        (0.50, 0.30),  # workstation log
        (0.91, 0.25),  # access reader
        (0.82, 0.56),  # maintenance note
        (0.88, 0.75),  # broken seal
    ]
    for x, y in coordinates:
        result = engine.inspect(session, case, x, y)
        assert result["locked"] is False

    required = case.solution.required_evidence
    wrong = engine.solve(session, case, "park-minho", required)
    assert wrong.solved is False
    assert wrong.culprit_correct is False

    solved = engine.solve(session, case, "yoon-seojin", required)
    assert solved.solved is True
    assert solved.citations_valid is True
    assert solved.evidence_complete is True
    assert solved.rationale


def test_undiscovered_citation_is_rejected():
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)

    result = engine.solve(
        session,
        case,
        case.solution.culprit_id,
        case.solution.required_evidence,
    )

    assert result.solved is False
    assert result.verdict_revealed is False
    assert result.culprit_correct is None
    assert result.citations_valid is False
    assert result.invalid_citations


def test_repeated_culprit_guesses_do_not_reveal_correctness():
    case = load_case("ai-lab-secret")
    engine = InvestigationEngine()
    session = engine.create_session(case)

    results = [engine.solve(session, case, suspect.id, []) for suspect in case.suspects]

    assert all(result.verdict_revealed is False for result in results)
    assert all(result.culprit_correct is None for result in results)
    assert len({result.message for result in results}) == 1
    assert all(result.rationale is None for result in results)
