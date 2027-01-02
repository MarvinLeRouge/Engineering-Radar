"""Human decisions on a criterion that a later audit of the same commit does not measure."""

import subprocess

import pytest
from radar_audit.config import PortfolioConfig
from radar_audit.orchestrator import execute_audit
from radar_audit.runner import RawToolOutput
from radar_audit.scoring import score_repository
from radar_core.enums import FindingStatus, HumanVerdict
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.links import FindingImprovementTaskLink
from radar_core.models.roadmap import ImprovementTask
from sqlmodel import select

from tests.git_helpers import init_git_repo

CSP = {"name": "content-security-policy", "result": "csp-not-implemented", "score_modifier": -25}
FRAME = {"name": "x-frame-options", "result": "not-implemented", "score_modifier": -20}
COMPOSE = (
    "services:\n  app:\n    labels:\n      traefik.http.routers.app.rule: Host(`app.example.com`)\n"
)


class _HeadersRunner:
    tool_name = "mdn-http-observatory"
    tool_version = "1.7.2"
    supported_stacks: frozenset[str] = frozenset()
    scope = "repo"
    timeout_s = 1

    def __init__(self, tests):
        self._tests = tests

    def run(self, target_path, exclude_paths):
        return RawToolOutput("stub", {"host": "app.example.com", "tests": self._tests}, 0, 1)


@pytest.fixture
def audit(db_session, tmp_path):
    """Audit and score the same commit; no argument means the headers are not measured."""
    init_git_repo(tmp_path / "repo", files={"docker-compose.prod.yml": COMPOSE})
    config = PortfolioConfig(repos_root=tmp_path, repositories=["repo"])

    def _audit(*tests):
        runners = [_HeadersRunner(list(tests))] if tests else []
        execute_audit(db_session, config, "repo", runners)
        return score_repository(db_session, "repo")

    return _audit


def _header_findings(db_session):
    findings = db_session.exec(select(Finding)).all()
    return {f.description.split(":")[0]: f for f in findings if "points)" in f.description}


def _decide(db_session, name, **decision):
    finding = _header_findings(db_session)[name]
    for field, value in decision.items():
        setattr(finding, field, value)
    db_session.add(finding)
    db_session.commit()


@pytest.mark.parametrize(
    "decision",
    [
        {"human_verdict": HumanVerdict.FALSE_POSITIVE, "verdict_note": "set by the CDN"},
        {"status": FindingStatus.WONT_FIX, "verdict_note": "accepted"},
    ],
)
def test_a_decision_survives_an_audit_that_does_not_measure_the_criterion(
    audit, db_session, decision
):
    audit(CSP, FRAME)
    _decide(db_session, CSP["name"], **decision)

    audit()
    audit()

    kept = _header_findings(db_session)
    assert set(kept) == {CSP["name"]}
    assert {field: getattr(kept[CSP["name"]], field) for field in decision} == decision
    recommendations = db_session.exec(select(Recommendation)).all()
    assert kept[CSP["name"]].id in {r.finding_id for r in recommendations}

    audit(CSP, FRAME)

    measured = _header_findings(db_session)
    assert set(measured) == {CSP["name"], FRAME["name"]}
    assert {field: getattr(measured[CSP["name"]], field) for field in decision} == decision
    assert measured[FRAME["name"]].human_verdict == HumanVerdict.UNREVIEWED


def test_a_fixed_finding_does_not_stay_once_the_criterion_is_measured(audit, db_session):
    audit(CSP, FRAME)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)

    audit(FRAME)

    assert set(_header_findings(db_session)) == {FRAME["name"]}


def test_measuring_again_does_not_duplicate_the_kept_finding(audit, db_session):
    audit(CSP)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)
    audit()
    audit(CSP)

    findings = db_session.exec(select(Finding)).all()
    assert len([f for f in findings if f.description.startswith(CSP["name"])]) == 1


def test_a_verdict_reverted_on_a_kept_finding_stays_reverted(audit, db_session):
    audit(CSP)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)
    audit()
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.UNREVIEWED)

    audit(CSP)

    assert _header_findings(db_session)[CSP["name"]].human_verdict == HumanVerdict.UNREVIEWED


def test_the_task_of_a_kept_finding_is_left_as_it_was(audit, db_session):
    audit(CSP, FRAME)
    _decide(db_session, CSP["name"], status=FindingStatus.WONT_FIX)
    before = {t.id: t.description for t in db_session.exec(select(ImprovementTask)).all()}

    audit()

    after = {t.id: t.description for t in db_session.exec(select(ImprovementTask)).all()}
    assert after == before
    kept = _header_findings(db_session)[CSP["name"]]
    links = db_session.exec(select(FindingImprovementTaskLink)).all()
    assert kept.id in {link.finding_id for link in links}


def test_a_decision_goes_away_once_the_criterion_is_not_applicable(audit, db_session, monkeypatch):
    audit(CSP)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)
    monkeypatch.setattr(
        "radar_audit.normalizers.http_security_headers.deployed_host", lambda path: None
    )

    audit()

    assert _header_findings(db_session) == {}


@pytest.mark.parametrize("step", ["_carry_forward_human_verdicts", "_drop_measured_decisions"])
def test_a_decision_survives_a_crash_during_scoring(audit, db_session, monkeypatch, step):
    audit(CSP)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)

    def crash(*args):
        raise RuntimeError("killed")

    with monkeypatch.context() as patch:
        patch.setattr(f"radar_audit.scoring.{step}", crash)
        with pytest.raises(RuntimeError):
            score_repository(db_session, "repo")
    db_session.rollback()

    score_repository(db_session, "repo")

    findings = db_session.exec(select(Finding)).all()
    verdicts = [f.human_verdict for f in findings if f.description.startswith(CSP["name"])]
    assert verdicts == [HumanVerdict.FALSE_POSITIVE]


def test_a_reverted_verdict_from_an_older_commit_does_not_come_back(audit, db_session, tmp_path):
    audit(CSP)
    _decide(db_session, CSP["name"], human_verdict=HumanVerdict.FALSE_POSITIVE)
    commit = ["git", "commit", "--allow-empty", "-qm", "next"]
    subprocess.run(commit, cwd=tmp_path / "repo", check=True)
    run = audit(CSP)

    def latest():
        findings = db_session.exec(select(Finding).where(Finding.scoring_run_id == run.id)).all()
        return next(f for f in findings if f.description.startswith(CSP["name"]))

    assert latest().human_verdict == HumanVerdict.FALSE_POSITIVE
    reverted = latest()
    reverted.human_verdict = HumanVerdict.UNREVIEWED
    db_session.add(reverted)
    db_session.commit()

    audit(CSP)

    assert latest().human_verdict == HumanVerdict.UNREVIEWED
