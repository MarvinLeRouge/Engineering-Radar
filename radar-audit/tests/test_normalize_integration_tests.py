from radar_audit.normalizers.integration_tests import normalize_integration_tests
from radar_audit.normalizers.shared import get_criterion, get_or_create_scoring_run
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Recommendation
from radar_core.models.repository import Repository
from sqlmodel import select

from tests.finding_helpers import no_findings, single_repo_level_finding


def _setup(db_session):
    repo = Repository(name="fixture", path="/tmp/fixture")
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    audit = Audit(repository_id=repo.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    db_session.refresh(audit)
    methodology_version = seed_taxonomy(db_session)
    scoring_run = get_or_create_scoring_run(db_session, audit, methodology_version)
    criterion = get_criterion(
        db_session, methodology_version.id, "Testing & reliability", "Integration tests"
    )
    return audit, scoring_run, criterion


def _tool_result(audit_id, total, integration, excluded=None):
    return ToolResult(
        audit_id=audit_id,
        tool_name="integration-test-heuristic",
        tool_version="1.0.0",
        subproject_path=".",
        command="stub",
        raw_output={
            "total_test_files": total,
            "integration_test_files": integration,
            "files": [],
            **({"excluded": excluded} if excluded is not None else {}),
        },
        exit_code=0,
        duration_ms=10,
    )


def test_scores_ten_when_ratio_above_50_percent(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=10, integration=6)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 10.0


def test_scores_zero_when_no_integration_tests_present(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=5, integration=0)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 0.0


def test_returns_none_when_no_test_files_at_all(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=0, integration=0)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score is None


def test_returns_none_when_no_relevant_tool_results(db_session):
    audit, scoring_run, criterion = _setup(db_session)

    score = normalize_integration_tests(db_session, scoring_run, criterion, [])

    assert score is None


def test_partial_ratio_explains_score_with_a_repo_level_finding(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=20, integration=2)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score.value == 4.0
    finding = single_repo_level_finding(db_session, criterion)
    assert "2 of 20" in finding.description
    assert finding.severity == "LOW"


def test_no_integration_tests_finding_is_medium(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=5, integration=0)
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert single_repo_level_finding(db_session, criterion).severity == "MEDIUM"


def test_fingerprint_survives_a_changed_ratio(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    first = _tool_result(audit.id, total=20, integration=2)
    db_session.add(first)
    db_session.commit()
    normalize_integration_tests(db_session, scoring_run, criterion, [first])
    first_fingerprint = single_repo_level_finding(db_session, criterion).fingerprint

    from radar_core.models.finding import Finding, Recommendation
    from sqlmodel import delete

    db_session.exec(delete(Recommendation))
    db_session.exec(delete(Finding))
    second = _tool_result(audit.id, total=20, integration=3)
    db_session.add(second)
    db_session.commit()
    normalize_integration_tests(db_session, scoring_run, criterion, [second])

    assert single_repo_level_finding(db_session, criterion).fingerprint == first_fingerprint


def test_top_band_creates_no_finding(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=10, integration=6)
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert no_findings(db_session, criterion)


def test_finding_names_the_backend_scope_and_what_was_left_out(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(
        audit.id, total=131, integration=11, excluded={"e2e_or_smoke": 5, "frontend": 49}
    )
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    description = single_repo_level_finding(db_session, criterion).description
    assert description == (
        "11 of 131 backend test files are integration tests (8%), "
        "49 frontend and 5 e2e/smoke files left out"
    )


def test_only_frontend_or_e2e_tests_is_not_scored(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(
        audit.id, total=0, integration=0, excluded={"e2e_or_smoke": 2, "frontend": 30}
    )
    db_session.add(tool_result)
    db_session.commit()

    assert normalize_integration_tests(db_session, scoring_run, criterion, [tool_result]) is None


def test_a_single_left_out_file_reads_in_the_singular(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(
        audit.id, total=10, integration=1, excluded={"e2e_or_smoke": 1, "frontend": 0}
    )
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    description = single_repo_level_finding(db_session, criterion).description
    assert description.endswith(", 1 e2e/smoke file left out")


def test_finding_breaks_integration_files_down_by_signal(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tool_result(audit.id, total=40, integration=3)
    tool_result.raw_output = {
        **tool_result.raw_output,
        "files": [
            {"path": "a", "is_integration": True, "signal": "real-database"},
            {"path": "b", "is_integration": True, "signal": "real-database"},
            {"path": "c", "is_integration": True, "signal": "http-client"},
            {"path": "d", "is_integration": False, "signal": None},
        ],
    }
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    description = single_repo_level_finding(db_session, criterion).description
    assert description.endswith("(by signal: 2 real database, 1 HTTP client)")


def _route_result(audit_id, groups, reached, total=10, integration=1):
    tool_result = _tool_result(audit_id, total=total, integration=integration)
    tool_result.raw_output = {
        **tool_result.raw_output,
        "route_groups": groups,
        "reached_route_groups": reached,
    }
    return tool_result


def test_an_api_is_scored_on_the_share_of_route_groups_reached(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    expected = {0: 0.0, 1: 4.0, 2: 4.0, 3: 6.0, 4: 6.0, 5: 8.0, 6: 8.0, 7: 10.0, 8: 10.0}
    groups = [f"g{i}" for i in range(8)]
    values = {}
    for reached in expected:
        tool_result = _route_result(audit.id, groups, groups[:reached])
        values[reached] = normalize_integration_tests(
            db_session, scoring_run, criterion, [tool_result]
        ).value

    assert values == expected


def test_the_finding_lists_the_route_groups_no_integration_test_reaches(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _route_result(audit.id, ["auth", "photos", "quests", "search"], ["auth"])
    db_session.add(tool_result)
    db_session.commit()

    normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    finding = single_repo_level_finding(db_session, criterion)
    assert finding.description.startswith(
        "1 of 4 API route groups reached by an integration test (25%); "
        "not reached: /photos, /quests, /search"
    )
    recommendation = db_session.exec(
        select(Recommendation).where(Recommendation.finding_id == finding.id)
    ).one()
    assert "/photos" in recommendation.text


def test_every_route_group_reached_scores_ten_without_finding(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _route_result(audit.id, ["auth"], ["auth"], total=40, integration=1)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score.value == 10.0
    assert no_findings(db_session, criterion)


def test_without_api_routes_the_file_ratio_still_scores(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _route_result(audit.id, [], [], total=10, integration=6)
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_integration_tests(db_session, scoring_run, criterion, [tool_result])

    assert score.value == 10.0
