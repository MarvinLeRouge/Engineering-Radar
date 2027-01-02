from datetime import UTC, datetime

from radar_core.enums import (
    Confidence,
    FindingSeverity,
    FindingStatus,
    HumanVerdict,
    ScoreLevel,
    ScoringModel,
)
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.methodology import Category, Criterion, MethodologyVersion
from radar_core.models.repository import Repository
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import select


def _make_repository(db_session, name="repo"):
    repo = Repository(name=name, path=f"/tmp/{name}")
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)
    return repo


def _make_scoring_run(db_session, repository, global_score, commit_sha="a" * 40):
    audit = Audit(repository_id=repository.id, commit_sha=commit_sha, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    db_session.refresh(audit)

    methodology_version = MethodologyVersion(version_label=f"v-{repository.id}-{global_score}")
    db_session.add(methodology_version)
    db_session.commit()
    db_session.refresh(methodology_version)

    scoring_run = ScoringRun(
        audit_id=audit.id,
        methodology_version_id=methodology_version.id,
        global_score=global_score,
    )
    db_session.add(scoring_run)
    db_session.commit()
    db_session.refresh(scoring_run)
    return scoring_run


def test_list_repositories_returns_not_yet_audited_when_no_scoring_run(client, db_session):
    _make_repository(db_session, "repo-a")

    response = client.get("/repositories")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["audit_status"] == "not_yet_audited"
    assert body[0]["global_score"] is None


def test_list_repositories_returns_global_score_when_scored(client, db_session):
    repo = _make_repository(db_session, "repo-b")
    _make_scoring_run(db_session, repo, global_score=7.5)

    response = client.get("/repositories")

    assert response.status_code == 200
    body = response.json()
    assert body[0]["audit_status"] == "scored"
    assert body[0]["global_score"] == 7.5


def test_list_repositories_is_sorted_by_name_ignoring_case(client, db_session):
    for name in ["Summit-Stats", "engineering-radar", "HexaRot", "GeoChallenge-Tracker"]:
        _make_repository(db_session, name)

    response = client.get("/repositories")

    assert [repo["name"] for repo in response.json()] == [
        "engineering-radar",
        "GeoChallenge-Tracker",
        "HexaRot",
        "Summit-Stats",
    ]


def test_get_repository_returns_404_when_missing(client):
    response = client.get("/repositories/999")

    assert response.status_code == 404


def test_get_repository_returns_detail(client, db_session):
    repo = _make_repository(db_session, "repo-c")

    response = client.get(f"/repositories/{repo.id}")

    assert response.status_code == 200
    assert response.json()["name"] == "repo-c"


def _seed_category_and_criterion(db_session, methodology_version_id, name="Dependency vulns"):
    category = Category(
        methodology_version_id=methodology_version_id, name="Security", weight=1.0, order=1
    )
    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)

    criterion = Criterion(
        category_id=category.id,
        name=name,
        description="...",
        weight=1.0,
        scoring_model=ScoringModel.FIXED_SCALE,
    )
    db_session.add(criterion)
    db_session.commit()
    db_session.refresh(criterion)
    return category, criterion


def test_get_repository_report_returns_404_when_no_score(client, db_session):
    repo = _make_repository(db_session, "repo-no-score")

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 404


def test_get_repository_report_includes_findings_and_recommendations(client, db_session):
    repo = _make_repository(db_session, "repo-with-findings")
    scoring_run = _make_scoring_run(db_session, repo, global_score=5.0)
    category, criterion = _seed_category_and_criterion(
        db_session, scoring_run.methodology_version_id
    )

    score = Score(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=4.0,
        confidence=Confidence.HIGH,
    )
    db_session.add(score)
    db_session.commit()

    finding = Finding(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        severity=FindingSeverity.HIGH,
        description="a vulnerable dependency",
        confidence=Confidence.HIGH,
    )
    db_session.add(finding)
    db_session.commit()
    db_session.refresh(finding)

    db_session.add(Recommendation(finding_id=finding.id, text="upgrade the dependency"))
    db_session.commit()

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    body = response.json()
    criterion_report = body["categories"][0]["criteria"][0]
    assert criterion_report["status"] == "scored"
    assert criterion_report["value"] == 4.0
    assert criterion_report["findings"][0]["recommendation"] == "upgrade the dependency"


def test_get_repository_report_orders_findings_by_severity_then_magnitude(client, db_session):
    repo = _make_repository(db_session, "repo-with-ordered-findings")
    scoring_run = _make_scoring_run(db_session, repo, global_score=5.0)
    category, criterion = _seed_category_and_criterion(
        db_session, scoring_run.methodology_version_id
    )

    score = Score(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=2.0,
        confidence=Confidence.HIGH,
    )
    db_session.add(score)
    low_magnitude = Finding(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        severity=FindingSeverity.MEDIUM,
        description="small has cyclomatic complexity 11",
        magnitude=11.0,
        confidence=Confidence.HIGH,
    )
    high_magnitude = Finding(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        severity=FindingSeverity.MEDIUM,
        description="worst has cyclomatic complexity 42",
        magnitude=42.0,
        confidence=Confidence.HIGH,
    )
    # Inserted in an order that would be wrong if findings were left unsorted.
    db_session.add(low_magnitude)
    db_session.add(high_magnitude)
    db_session.commit()

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    findings = response.json()["categories"][0]["criteria"][0]["findings"]
    descriptions = [f["description"] for f in findings]
    assert descriptions == [
        "worst has cyclomatic complexity 42",
        "small has cyclomatic complexity 11",
    ]


def test_get_repository_report_marks_unscored_criterion_as_not_yet_audited(client, db_session):
    repo = _make_repository(db_session, "repo-partial")
    scoring_run = _make_scoring_run(db_session, repo, global_score=5.0)
    _seed_category_and_criterion(db_session, scoring_run.methodology_version_id)

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    criterion_report = response.json()["categories"][0]["criteria"][0]
    assert criterion_report["status"] == "not_yet_audited"
    assert criterion_report["value"] is None


def test_get_repository_report_marks_not_applicable_criterion_with_null_value(client, db_session):
    repo = _make_repository(db_session, "repo-na-criterion")
    scoring_run = _make_scoring_run(db_session, repo, global_score=5.0)
    _category, criterion = _seed_category_and_criterion(
        db_session, scoring_run.methodology_version_id
    )

    score = Score(
        scoring_run_id=scoring_run.id,
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=0.0,
        confidence=Confidence.HIGH,
        na_reason="no dependencies to scan",
    )
    db_session.add(score)
    db_session.commit()

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    criterion_report = response.json()["categories"][0]["criteria"][0]
    assert criterion_report["status"] == "not_applicable"
    assert criterion_report["value"] is None


def test_get_repository_report_says_where_a_live_criterion_was_measured(client, db_session):
    repo = _make_repository(db_session, "repo-live")
    scoring_run = _make_scoring_run(db_session, repo, global_score=5.0)
    category, other = _seed_category_and_criterion(db_session, scoring_run.methodology_version_id)
    live = Criterion(
        category_id=category.id,
        name="HTTP security headers",
        description="...",
        weight=1.0,
        scoring_model=ScoringModel.FIXED_SCALE,
    )
    db_session.add(live)
    db_session.commit()
    for criterion in (live, other):
        db_session.add(
            Score(
                scoring_run_id=scoring_run.id,
                criterion_id=criterion.id,
                level=ScoreLevel.CRITERION,
                value=5.0,
                confidence=Confidence.MEDIUM,
            )
        )
    db_session.add(
        ToolResult(
            audit_id=scoring_run.audit_id,
            subproject_path=".",
            tool_name="mdn-http-observatory",
            tool_version="1.7.2",
            command="stub",
            raw_output={"host": "app.example.com", "tests": []},
            exit_code=0,
            ran_at=datetime(2027, 1, 2, 15, 0, tzinfo=UTC),
            duration_ms=1,
        )
    )
    db_session.commit()

    response = client.get(f"/repositories/{repo.id}/report")

    criteria = {c["name"]: c for c in response.json()["categories"][0]["criteria"]}
    measured = criteria["HTTP security headers"]
    assert measured["measured_host"] == "app.example.com"
    assert measured["measured_at"].startswith("2027-01-02T15:00:00")
    assert criteria[other.name]["measured_host"] is None


def test_get_repository_report_with_scoring_run_id_returns_that_specific_run(client, db_session):
    repo = _make_repository(db_session, "repo-history")
    older_run = _make_scoring_run(db_session, repo, global_score=3.0, commit_sha="a" * 40)
    _seed_category_and_criterion(db_session, older_run.methodology_version_id)
    newer_run = _make_scoring_run(db_session, repo, global_score=8.0, commit_sha="b" * 40)
    _seed_category_and_criterion(db_session, newer_run.methodology_version_id)

    response = client.get(f"/repositories/{repo.id}/report?scoring_run_id={older_run.id}")

    assert response.status_code == 200
    assert response.json()["scored_at"] is not None
    assert response.json()["global_score"] == 3.0
    # Without the param, the latest run (8.0) would be returned instead.
    default_response = client.get(f"/repositories/{repo.id}/report")
    assert default_response.json() != response.json()


def test_get_repository_report_returns_404_for_unknown_scoring_run_id(client, db_session):
    repo = _make_repository(db_session, "repo-bad-history")
    _make_scoring_run(db_session, repo, global_score=5.0)

    response = client.get(f"/repositories/{repo.id}/report?scoring_run_id=999999")

    assert response.status_code == 404


def test_get_repository_report_returns_404_when_scoring_run_belongs_to_another_repository(
    client, db_session
):
    repo_a = _make_repository(db_session, "repo-mine")
    repo_b = _make_repository(db_session, "repo-other")
    _make_scoring_run(db_session, repo_a, global_score=5.0)
    other_run = _make_scoring_run(db_session, repo_b, global_score=9.0)

    response = client.get(f"/repositories/{repo_a.id}/report?scoring_run_id={other_run.id}")

    assert response.status_code == 404


def _add_report_finding(db_session, scoring_run, criterion, severity, **overrides):
    db_session.add(
        Finding(
            scoring_run_id=scoring_run.id,
            criterion_id=criterion.id,
            severity=severity,
            confidence=Confidence.HIGH,
            **{"description": "a finding", **overrides},
        )
    )
    db_session.commit()


def test_get_repository_report_includes_weighted_risk_of_that_run(client, db_session):
    repo = _make_repository(db_session, "repo-risk")
    older = _make_scoring_run(db_session, repo, global_score=4.0, commit_sha="b" * 40)
    latest = _make_scoring_run(db_session, repo, global_score=6.0)
    _, criterion = _seed_category_and_criterion(db_session, latest.methodology_version_id)
    _add_report_finding(db_session, latest, criterion, FindingSeverity.CRITICAL)
    _add_report_finding(db_session, latest, criterion, FindingSeverity.LOW)
    _add_report_finding(db_session, latest, criterion, FindingSeverity.LOW)
    _add_report_finding(
        db_session, latest, criterion, FindingSeverity.HIGH, status=FindingStatus.WONT_FIX
    )
    _add_report_finding(
        db_session,
        latest,
        criterion,
        FindingSeverity.HIGH,
        human_verdict=HumanVerdict.FALSE_POSITIVE,
    )
    _add_report_finding(db_session, older, criterion, FindingSeverity.CRITICAL)

    body = client.get(f"/repositories/{repo.id}/report").json()

    risk = {entry["severity"]: entry for entry in body["risk"]}
    assert list(risk) == ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    assert risk["CRITICAL"] == {
        "severity": "CRITICAL",
        "weight": 64,
        "count": 1,
        "excluded": 0,
        "wont_fix": 0,
        "blocked": 0,
        "weighted": 64,
    }
    assert risk["HIGH"]["count"] == 0
    assert risk["HIGH"]["excluded"] == 2
    assert risk["HIGH"]["wont_fix"] == 1
    assert risk["LOW"]["weighted"] == 2
    assert body["risk_index"] == 66
    assert body["actionable_risk_index"] == 66

    historical = client.get(f"/repositories/{repo.id}/report?scoring_run_id={older.id}").json()
    assert historical["risk_index"] == 64


def test_get_repository_report_gives_the_risk_actionable_now(client, db_session):
    repo = _make_repository(db_session, "repo-actionable-risk")
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    _, criterion = _seed_category_and_criterion(db_session, run.methodology_version_id)
    _add_report_finding(db_session, run, criterion, FindingSeverity.HIGH)
    _add_report_finding(db_session, run, criterion, FindingSeverity.HIGH, fix_available=False)

    body = client.get(f"/repositories/{repo.id}/report").json()

    high = next(entry for entry in body["risk"] if entry["severity"] == "HIGH")
    assert high["blocked"] == 1
    assert (body["risk_index"], body["actionable_risk_index"]) == (32, 16)


def test_badge_returns_404_when_repository_missing(client):
    response = client.get("/repositories/999/badge")

    assert response.status_code == 404


def test_badge_shows_not_yet_audited_when_no_scoring_run(client, db_session):
    repo = _make_repository(db_session, "repo-badge-unscored")

    response = client.get(f"/repositories/{repo.id}/badge")

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "not yet audited"
    assert body["color"] == "lightgrey"
    assert body["schemaVersion"] == 1


def test_badge_shows_not_yet_audited_when_global_score_is_none(client, db_session):
    repo = _make_repository(db_session, "repo-badge-null-score")
    _make_scoring_run(db_session, repo, global_score=None)

    response = client.get(f"/repositories/{repo.id}/badge")

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "not yet audited"
    assert body["color"] == "lightgrey"


def test_badge_color_reflects_global_score(client, db_session):
    repo = _make_repository(db_session, "repo-badge-high-score")
    _make_scoring_run(db_session, repo, global_score=8.5)

    response = client.get(f"/repositories/{repo.id}/badge")

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "85/100"
    assert body["color"] == "brightgreen"


def test_get_repository_report_includes_each_finding_verdict_note(client, db_session):
    repo = _make_repository(db_session, "repo-note")
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    _, criterion = _seed_category_and_criterion(db_session, run.methodology_version_id)
    _add_report_finding(
        db_session,
        run,
        criterion,
        FindingSeverity.HIGH,
        status=FindingStatus.WONT_FIX,
        verdict_note="Waiting for an upstream fix",
    )

    body = client.get(f"/repositories/{repo.id}/report").json()

    findings = body["categories"][0]["criteria"][0]["findings"]
    assert findings[0]["verdict_note"] == "Waiting for an upstream fix"


def test_get_repository_report_flags_implemented_criteria_and_categories(client, db_session):
    repo = _make_repository(db_session, "repo-implemented-report")
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    category, criterion = _seed_category_and_criterion(db_session, run.methodology_version_id)
    criterion.implemented = True
    db_session.add(criterion)
    db_session.add(
        Criterion(
            category_id=category.id,
            name="Planned check",
            description="...",
            weight=1.0,
            scoring_model=ScoringModel.FIXED_SCALE,
        )
    )
    planned_category = Category(
        methodology_version_id=run.methodology_version_id, name="Planned", weight=1.0, order=2
    )
    db_session.add(planned_category)
    db_session.commit()

    body = client.get(f"/repositories/{repo.id}/report").json()

    by_name = {c["name"]: c for c in body["categories"]}
    assert by_name["Security"]["implemented"] is True
    assert by_name["Planned"]["implemented"] is False
    criteria = {c["name"]: c["implemented"] for c in by_name["Security"]["criteria"]}
    assert criteria == {"Dependency vulns": True, "Planned check": False}


def test_get_repository_report_lists_unimplemented_categories_and_criteria_last(client, db_session):
    repo = _make_repository(db_session, "repo-unimplemented-last")
    run = _make_scoring_run(db_session, repo, global_score=6.0)

    def category(name, order):
        row = Category(
            methodology_version_id=run.methodology_version_id, name=name, weight=1.0, order=order
        )
        db_session.add(row)
        db_session.commit()
        db_session.refresh(row)
        return row

    def criterion(cat, name, implemented):
        db_session.add(
            Criterion(
                category_id=cat.id,
                name=name,
                description="...",
                weight=1.0,
                scoring_model=ScoringModel.FIXED_SCALE,
                implemented=implemented,
            )
        )
        db_session.commit()

    planned = category("Planned", 1)
    criterion(planned, "Planned check", False)
    built = category("Built", 2)
    criterion(built, "Not yet", False)
    criterion(built, "Done", True)

    body = client.get(f"/repositories/{repo.id}/report").json()

    assert [c["name"] for c in body["categories"]] == ["Built", "Planned"]
    assert [c["name"] for c in body["categories"][0]["criteria"]] == ["Done", "Not yet"]


def test_get_repository_report_handles_more_findings_than_sqlite_bound_parameters(
    client, db_session
):
    import sqlite3

    # SQLite caps bound parameters per statement; lower it so a few findings reproduce it.
    raw = db_session.connection().connection.driver_connection
    raw.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 50)
    repo = _make_repository(db_session, "repo-many-findings")
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    _, criterion = _seed_category_and_criterion(db_session, run.methodology_version_id)
    for _ in range(80):
        _add_report_finding(db_session, run, criterion, FindingSeverity.LOW)

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    assert len(response.json()["categories"][0]["criteria"][0]["findings"]) == 80


def _seed_paged_criterion(db_session, monkeypatch, name="repo-paged"):
    """A criterion with 5 findings (one dismissed) and a page size of 3."""
    monkeypatch.setattr("radar_api.routers.repositories.FINDINGS_PAGE_SIZE", 3)
    repo = _make_repository(db_session, name)
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    _, criterion = _seed_category_and_criterion(db_session, run.methodology_version_id)
    for index, severity in enumerate(
        [FindingSeverity.LOW, FindingSeverity.HIGH, FindingSeverity.LOW, FindingSeverity.HIGH]
    ):
        _add_report_finding(db_session, run, criterion, severity, description=f"finding {index}")
    _add_report_finding(
        db_session,
        run,
        criterion,
        FindingSeverity.LOW,
        description="dismissed",
        human_verdict=HumanVerdict.FALSE_POSITIVE,
    )
    return repo, run, criterion


def test_get_repository_report_sends_one_page_of_findings_with_full_counts(
    client, db_session, monkeypatch
):
    repo, run, _ = _seed_paged_criterion(db_session, monkeypatch)

    response = client.get(f"/repositories/{repo.id}/report")

    assert response.status_code == 200
    body = response.json()
    assert body["scoring_run_id"] == run.id
    criterion = body["categories"][0]["criteria"][0]
    assert [f["description"] for f in criterion["findings"]] == [
        "finding 1",
        "finding 3",
        "dismissed",
    ]
    assert criterion["findings_total"] == 5
    assert criterion["severity_counts"] == {"HIGH": 2, "LOW": 2}
    assert criterion["dismissed_count"] == 1


def test_get_repository_report_counts_are_empty_for_a_criterion_without_findings(
    client, db_session
):
    repo = _make_repository(db_session, "repo-no-findings")
    run = _make_scoring_run(db_session, repo, global_score=6.0)
    _seed_category_and_criterion(db_session, run.methodology_version_id)

    criterion = client.get(f"/repositories/{repo.id}/report").json()["categories"][0]["criteria"][0]

    assert criterion["findings"] == []
    assert criterion["findings_total"] == 0
    assert criterion["severity_counts"] == {}
    assert criterion["dismissed_count"] == 0


def test_criterion_findings_returns_the_next_page_in_report_order(client, db_session, monkeypatch):
    repo, run, criterion = _seed_paged_criterion(db_session, monkeypatch)
    finding = db_session.exec(select(Finding).where(Finding.description == "finding 2")).one()
    db_session.add(Recommendation(finding_id=finding.id, text="fix it"))
    db_session.commit()

    response = client.get(
        f"/repositories/{repo.id}/report/criteria/{criterion.id}/findings",
        params={"scoring_run_id": run.id, "offset": 3},
    )

    assert response.status_code == 200
    page = response.json()
    assert [f["description"] for f in page] == ["finding 0", "finding 2"]
    assert page[1]["recommendation"] == "fix it"


def test_criterion_findings_defaults_to_the_latest_run_and_ends_empty(
    client, db_session, monkeypatch
):
    repo, _, criterion = _seed_paged_criterion(db_session, monkeypatch)
    url = f"/repositories/{repo.id}/report/criteria/{criterion.id}/findings"

    assert len(client.get(url).json()) == 3
    assert client.get(url, params={"offset": 5}).json() == []


def test_criterion_findings_rejects_a_negative_offset(client, db_session, monkeypatch):
    repo, _, criterion = _seed_paged_criterion(db_session, monkeypatch)

    response = client.get(
        f"/repositories/{repo.id}/report/criteria/{criterion.id}/findings",
        params={"offset": -1},
    )

    assert response.status_code == 422


def test_criterion_findings_returns_404s(client, db_session, monkeypatch):
    repo, run, criterion = _seed_paged_criterion(db_session, monkeypatch)
    other = _make_repository(db_session, "repo-without-runs")

    assert (
        client.get(f"/repositories/999/report/criteria/{criterion.id}/findings").status_code == 404
    )
    assert client.get(f"/repositories/{repo.id}/report/criteria/999/findings").status_code == 404
    assert (
        client.get(
            f"/repositories/{repo.id}/report/criteria/{criterion.id}/findings",
            params={"scoring_run_id": run.id + 1},
        ).status_code
        == 404
    )
    assert (
        client.get(f"/repositories/{other.id}/report/criteria/{criterion.id}/findings").status_code
        == 404
    )
