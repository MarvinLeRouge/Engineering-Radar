from radar_audit.normalizers.container_image_vulnerabilities import (
    normalize_container_image_vulnerabilities,
)
from radar_audit.normalizers.shared import get_criterion, get_or_create_scoring_run
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.repository import Repository
from sqlmodel import select

from tests.finding_helpers import rescore_after_dismissing


def _make_scoring_run_and_criterion(db_session):
    repo = Repository(name="repo", path="/tmp/repo")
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
        db_session, methodology_version.id, "Security", "Container image vulnerabilities"
    )
    return audit, scoring_run, criterion


def _make_tool_result(db_session, audit, raw_output, subproject_path="."):
    tool_result = ToolResult(
        audit_id=audit.id,
        subproject_path=subproject_path,
        tool_name="trivy-image",
        tool_version="1.0.0",
        command="stub",
        raw_output=raw_output,
        exit_code=0,
        duration_ms=1,
    )
    db_session.add(tool_result)
    db_session.commit()
    db_session.refresh(tool_result)
    return tool_result


def test_no_image_found_returns_none(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    tool_result = _make_tool_result(db_session, audit, {"image_found": False})

    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )

    assert score is None


def test_image_found_with_no_vulnerabilities_scores_ten(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    tool_result = _make_tool_result(
        db_session, audit, {"image_found": True, "image": "app:latest", "vulnerabilities": []}
    )

    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )

    assert score.value == 10.0


def test_high_severity_vulnerability_scores_four_and_creates_a_finding(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    tool_result = _make_tool_result(
        db_session,
        audit,
        {
            "image_found": True,
            "image": "app:latest",
            "vulnerabilities": [
                {"id": "CVE-2024-1", "severity": "HIGH", "pkg": "openssl", "fix_version": "3.1"}
            ],
        },
    )

    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )

    assert score.value == 4.0
    findings = db_session.exec(select(Finding).where(Finding.criterion_id == criterion.id)).all()
    assert len(findings) == 1
    recommendations = db_session.exec(
        select(Recommendation).where(Recommendation.finding_id == findings[0].id)
    ).all()
    assert len(recommendations) == 1


def test_critical_severity_vulnerability_scores_two(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    tool_result = _make_tool_result(
        db_session,
        audit,
        {
            "image_found": True,
            "image": "app:latest",
            "vulnerabilities": [
                {"id": "CVE-2024-2", "severity": "CRITICAL", "pkg": "libx", "fix_version": "1.2"}
            ],
        },
    )

    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )

    assert score.value == 2.0


def test_false_positive_no_longer_weighs_on_the_score(db_session):
    test_critical_severity_vulnerability_scores_two(db_session)

    score = rescore_after_dismissing(
        db_session, normalize_container_image_vulnerabilities, lambda f: f.severity == "CRITICAL"
    )

    assert score.value == 10.0


def test_same_vulnerability_in_two_images_gives_one_finding_per_image(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    vulnerable = {
        "image_found": True,
        "vulnerabilities": [{"id": "CVE-2024-1", "severity": "HIGH", "pkg": "openssl"}],
    }
    api = _make_tool_result(db_session, audit, vulnerable, subproject_path="radar-api")
    cli = _make_tool_result(db_session, audit, vulnerable, subproject_path="radar-audit")

    normalize_container_image_vulnerabilities(db_session, scoring_run, criterion, [api, cli])

    findings = db_session.exec(select(Finding).where(Finding.criterion_id == criterion.id)).all()
    assert sorted(f.file for f in findings) == ["radar-api", "radar-audit"]
    assert len({f.fingerprint for f in findings}) == 2


def _score_vulnerabilities(db_session, vulnerabilities):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    tool_result = _make_tool_result(
        db_session,
        audit,
        {"image_found": True, "image": "app:latest", "vulnerabilities": vulnerabilities},
    )
    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )
    findings = db_session.exec(select(Finding).where(Finding.criterion_id == criterion.id)).all()
    return score, findings


def _recommendation_text(db_session, finding):
    return db_session.exec(
        select(Recommendation.text).where(Recommendation.finding_id == finding.id)
    ).one()


def test_vulnerabilities_without_an_upstream_fix_only_lower_the_score_to_eight(db_session):
    score, findings = _score_vulnerabilities(
        db_session,
        [
            {"id": "CVE-1", "severity": "CRITICAL", "pkg": "libx", "fix_version": None},
            {"id": "CVE-2", "severity": "HIGH", "pkg": "liby", "status": "affected"},
        ],
    )

    assert score.value == 8.0
    assert [f.fix_available for f in findings] == [False, False]


def test_fixable_vulnerabilities_set_the_band_even_next_to_unfixed_ones(db_session):
    score, findings = _score_vulnerabilities(
        db_session,
        [
            {"id": "CVE-1", "severity": "CRITICAL", "pkg": "libx", "fix_version": None},
            {"id": "CVE-2", "severity": "HIGH", "pkg": "liby", "fix_version": "2.0"},
        ],
    )

    assert score.value == 4.0
    assert {f.description: f.fix_available for f in findings} == {
        "CVE-1: libx": False,
        "CVE-2: liby": True,
    }


def test_recommendation_names_the_fix_version_or_the_missing_fix(db_session):
    _, findings = _score_vulnerabilities(
        db_session,
        [
            {"id": "CVE-1", "severity": "HIGH", "pkg": "libx", "status": "will_not_fix"},
            {"id": "CVE-2", "severity": "HIGH", "pkg": "liby", "fix_version": "2.0"},
        ],
    )

    texts = {f.description: _recommendation_text(db_session, f) for f in findings}
    assert "2.0" in texts["CVE-2: liby"]
    assert "No upstream fix" in texts["CVE-1: libx"]
    assert "will_not_fix" in texts["CVE-1: libx"]


def test_dismissed_unfixed_vulnerability_no_longer_holds_the_score_at_eight(db_session):
    _score_vulnerabilities(
        db_session, [{"id": "CVE-1", "severity": "HIGH", "pkg": "libx", "fix_version": None}]
    )

    score = rescore_after_dismissing(
        db_session, normalize_container_image_vulnerabilities, lambda f: True
    )

    assert score.value == 10.0


def test_failed_scan_returns_none(db_session):
    audit, scoring_run, criterion = _make_scoring_run_and_criterion(db_session)
    raw_output = {"image_found": True, "image": "app:latest", "stdout": "daemon error"}
    tool_result = _make_tool_result(db_session, audit, raw_output)

    score = normalize_container_image_vulnerabilities(
        db_session, scoring_run, criterion, [tool_result]
    )

    assert score is None
