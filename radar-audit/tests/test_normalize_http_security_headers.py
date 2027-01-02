import pytest
from radar_audit.normalizers.http_security_headers import normalize_http_security_headers
from radar_audit.normalizers.shared import (
    get_criterion,
    get_or_create_scoring_run,
    set_dismissed_fingerprints,
)
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.enums import FindingSeverity
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding
from radar_core.models.repository import Repository
from sqlmodel import select

CSP = ("content-security-policy", "csp-not-implemented", -25)
FRAME = ("x-frame-options", "x-frame-options-not-implemented", -20)
SNIFF = ("x-content-type-options", "x-content-type-options-not-implemented", -5)
BONUS = ("strict-transport-security", "hsts-preloaded", 5)


@pytest.fixture
def score(db_session, tmp_path):
    """Score a raw output, or the lack of one (None: the live checks were not allowed)."""
    repo = Repository(name="repo", path=str(tmp_path))
    db_session.add(repo)
    db_session.commit()
    audit = Audit(repository_id=repo.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    version = seed_taxonomy(db_session)
    run = get_or_create_scoring_run(db_session, audit, version)
    criterion = get_criterion(db_session, version.id, "Security", "HTTP security headers")

    def _score(raw_output):
        results = []
        if raw_output is not None:
            results = [
                ToolResult(
                    audit_id=audit.id,
                    subproject_path=".",
                    tool_name="mdn-http-observatory",
                    tool_version="1.7.2",
                    command="stub",
                    raw_output=raw_output,
                    exit_code=0,
                    duration_ms=1,
                )
            ]
            db_session.add_all(results)
            db_session.commit()
        return normalize_http_security_headers(db_session, run, criterion, results)

    return _score


def _scan(*tests):
    return {
        "host": "app.example.com",
        "tests": [{"name": n, "result": r, "score_modifier": m} for n, r, m in tests],
    }


def _deploy(tmp_path):
    (tmp_path / "docker-compose.prod.yml").write_text(
        "services:\n  app:\n    labels:\n"
        "      traefik.http.routers.app.rule: Host(`app.example.com`)\n"
    )


def test_penalties_are_subtracted_from_100(score, db_session):
    assert score(_scan(CSP, FRAME, SNIFF)).value == pytest.approx(5.0)

    findings = db_session.exec(select(Finding)).all()
    assert {(f.description, f.severity) for f in findings} == {
        ("content-security-policy: csp-not-implemented (-25 points)", FindingSeverity.MEDIUM),
        ("x-frame-options: x-frame-options-not-implemented (-20 points)", FindingSeverity.MEDIUM),
        (
            "x-content-type-options: x-content-type-options-not-implemented (-5 points)",
            FindingSeverity.LOW,
        ),
    }


def test_bonuses_are_ignored(score):
    assert score(_scan(BONUS)).value == 10.0


def test_a_bonus_does_not_offset_a_penalty(score):
    assert score(_scan(BONUS, SNIFF)).value == pytest.approx(9.5)


def test_score_never_goes_below_zero(score):
    heavy = [(f"test-{i}", "bad", -50) for i in range(3)]
    assert score(_scan(*heavy)).value == 0.0


def test_forty_points_or_more_is_high(score, db_session):
    score(_scan(("cookies", "cookies-session-without-secure-flag", -40)))
    assert db_session.exec(select(Finding)).one().severity == FindingSeverity.HIGH


def test_a_dismissed_finding_gives_its_points_back(score, db_session):
    score(_scan(CSP, SNIFF))
    csp = next(f for f in db_session.exec(select(Finding)) if "csp" in f.description)
    set_dismissed_fingerprints(db_session, {csp.fingerprint})

    assert score(_scan(CSP, SNIFF)).value == pytest.approx(9.5)


def test_no_deployed_address_is_not_applicable_even_without_the_option(score):
    assert "address" in score(None).na_reason
    assert "address" in score({"host": None}).na_reason


def test_a_deployed_site_that_was_not_measured_is_not_scored(score, tmp_path):
    _deploy(tmp_path)
    assert score(None) is None


def test_a_failed_scan_is_not_scored(score, tmp_path):
    _deploy(tmp_path)
    assert score({"host": "app.example.com", "error": "The site seems to be down."}) is None
