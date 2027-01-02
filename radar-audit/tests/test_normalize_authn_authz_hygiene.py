import pytest
from radar_audit.normalizers.authn_authz_hygiene import normalize_authn_authz_hygiene
from radar_audit.normalizers.shared import (
    get_criterion,
    get_or_create_scoring_run,
    set_dismissed_fingerprints,
)
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.enums import Confidence, FindingSeverity
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding
from radar_core.models.repository import Repository
from sqlmodel import select


@pytest.fixture
def score(db_session):
    """Score a list of (method, path, status) routes; None means the runner did not run."""
    repo = Repository(name="repo", path="/tmp/repo")
    db_session.add(repo)
    db_session.commit()
    audit = Audit(repository_id=repo.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    version = seed_taxonomy(db_session)
    run = get_or_create_scoring_run(db_session, audit, version)
    criterion = get_criterion(db_session, version.id, "Security", "AuthN/authZ hygiene")

    def _score(routes):
        if routes is None:
            return normalize_authn_authz_hygiene(db_session, run, criterion, [])
        result = ToolResult(
            audit_id=audit.id,
            subproject_path=".",
            tool_name="route-auth-heuristic",
            tool_version="1.0.0",
            command="stub",
            raw_output={
                "routes": [
                    {
                        "framework": "fastapi",
                        "method": method,
                        "path": path,
                        "status": status,
                        "file": "main.py",
                        "line": 3,
                    }
                    for method, path, status in routes
                ]
            },
            exit_code=0,
            duration_ms=1,
        )
        db_session.add(result)
        db_session.commit()
        return normalize_authn_authz_hygiene(db_session, run, criterion, [result])

    return _score


def _findings(db_session):
    return db_session.exec(select(Finding)).all()


def test_missing_tool_result_is_not_scored(score):
    assert score(None) is None


def test_no_route_is_not_applicable(score):
    assert score([]).na_reason == "No HTTP route detected"


def test_every_route_protected_or_public_scores_ten(score, db_session):
    result = score([("GET", "/health", "public"), ("POST", "/a", "protected")])
    assert (result.value, result.confidence) == (10.0, Confidence.MEDIUM)
    assert _findings(db_session) == []


@pytest.mark.parametrize(
    ("method", "severity", "value"),
    [
        ("GET", FindingSeverity.LOW, 8.0),
        ("WEBSOCKET", FindingSeverity.LOW, 8.0),
        ("POST", FindingSeverity.HIGH, 4.0),
        ("RESOURCE", FindingSeverity.HIGH, 4.0),
        ("ANY", FindingSeverity.HIGH, 4.0),
    ],
)
def test_severity_depends_on_the_method(score, db_session, method, severity, value):
    result = score([("GET", "/a", "protected"), (method, "/b", "unprotected")])
    assert result.value == value
    (finding,) = _findings(db_session)
    assert (finding.severity, finding.file, finding.line) == (severity, "main.py", 3)


def test_dismissed_route_leaves_the_score(score, db_session):
    routes = [("GET", "/a", "protected"), ("POST", "/b", "unprotected")]
    score(routes)
    set_dismissed_fingerprints(db_session, {_findings(db_session)[0].fingerprint})
    assert score(routes).value == 10.0


def test_no_protection_anywhere_gives_one_finding(score, db_session):
    result = score([("GET", "/a", "unprotected"), ("DELETE", "/b", "unprotected")])
    assert result.value == 4.0
    (finding,) = _findings(db_session)
    assert finding.severity == FindingSeverity.HIGH
    assert "2 routes" in finding.description


def test_dismissing_the_repository_finding_makes_it_not_applicable(score, db_session):
    routes = [("GET", "/a", "unprotected")]
    score(routes)
    set_dismissed_fingerprints(db_session, {_findings(db_session)[0].fingerprint})
    assert score(routes).na_reason is not None
