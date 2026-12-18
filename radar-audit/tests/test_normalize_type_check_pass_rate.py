# tests/test_normalize_type_check_pass_rate.py
from radar_audit.normalizers.shared import get_criterion, get_or_create_scoring_run
from radar_audit.normalizers.type_check_pass_rate import normalize_type_check_pass_rate
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.repository import Repository
from sqlmodel import select

from tests.finding_helpers import rescore_after_dismissing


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
        db_session, methodology_version.id, "Code quality", "Type-checking pass"
    )
    return audit, scoring_run, criterion


def test_scores_ten_when_mypy_is_fully_clean(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = ToolResult(
        audit_id=audit.id,
        tool_name="mypy",
        tool_version="1.0.0",
        subproject_path="backend",
        command="stub",
        raw_output={"diagnostics": [], "total_files": 3},
        exit_code=0,
        duration_ms=10,
    )
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 10.0


def test_lowers_score_and_adds_findings_for_phpstan_errors(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = ToolResult(
        audit_id=audit.id,
        tool_name="phpstan",
        tool_version="1.0.0",
        subproject_path="backend",
        command="stub",
        raw_output={
            "totals": {"errors": 1, "file_errors": 1},
            "files": {"src/A.php": {"errors": 1, "messages": [{"message": "bad type", "line": 5}]}},
            "errors": [],
        },
        exit_code=1,
        duration_ms=10,
    )
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    findings = db_session.exec(
        select(Finding).where(Finding.scoring_run_id == scoring_run.id)
    ).all()
    assert len(findings) == 1
    assert findings[0].file == "src/A.php"
    recommendations = db_session.exec(
        select(Recommendation).where(Recommendation.finding_id == findings[0].id)
    ).all()
    assert len(recommendations) == 1


def test_returns_none_when_no_relevant_tool_results(db_session):
    audit, scoring_run, criterion = _setup(db_session)

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [])

    assert score is None


def test_note_only_diagnostic_does_not_lower_score(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = ToolResult(
        audit_id=audit.id,
        tool_name="mypy",
        tool_version="1.0.0",
        subproject_path="backend",
        command="stub",
        raw_output={
            "diagnostics": [
                {"file": "a.py", "severity": "note", "message": "See config-resolution docs"}
            ],
            "total_files": 1,
        },
        exit_code=1,
        duration_ms=10,
    )
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 10.0


def test_error_diagnostic_still_lowers_score(db_session):
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = ToolResult(
        audit_id=audit.id,
        tool_name="mypy",
        tool_version="1.0.0",
        subproject_path="backend",
        command="stub",
        raw_output={
            "diagnostics": [{"file": "a.py", "severity": "error", "message": "Incompatible types"}],
            "total_files": 1,
        },
        exit_code=1,
        duration_ms=10,
    )
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 0.0
    findings = db_session.exec(
        select(Finding).where(Finding.scoring_run_id == scoring_run.id)
    ).all()
    assert len(findings) == 1
    recommendations = db_session.exec(
        select(Recommendation).where(Recommendation.finding_id == findings[0].id)
    ).all()
    assert len(recommendations) == 1


def test_tsc_diagnostic_without_severity_key_still_lowers_score(db_session):
    # tsc diagnostics (typescript_runner.py's regex parser) never populate a
    # "severity" key at all -- every line it captures is already a real
    # "error TSxxxx" line. The note-level filter must not treat a missing
    # key as "safe to ignore", or tsc scoring would silently break.
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = ToolResult(
        audit_id=audit.id,
        tool_name="tsc",
        tool_version="1.0.0",
        subproject_path="frontend",
        command="stub",
        raw_output={
            "diagnostics": [
                {"file": "a.ts", "line": 1, "column": 1, "code": "TS2322", "message": "Type error"}
            ],
            "total_files": 1,
        },
        exit_code=1,
        duration_ms=10,
    )
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 0.0


def test_file_whose_findings_are_all_false_positives_counts_as_clean_phpstan(db_session):
    test_lowers_score_and_adds_findings_for_phpstan_errors(db_session)

    score = rescore_after_dismissing(db_session, normalize_type_check_pass_rate, lambda f: True)

    assert score.value == 10.0


def test_file_whose_findings_are_all_false_positives_counts_as_clean_mypy(db_session):
    test_error_diagnostic_still_lowers_score(db_session)

    score = rescore_after_dismissing(db_session, normalize_type_check_pass_rate, lambda f: True)

    assert score.value == 10.0


def _tsc_result(audit, exit_code, diagnostics):
    return ToolResult(
        audit_id=audit.id,
        tool_name="tsc",
        tool_version="7.1.2",
        subproject_path="frontend",
        command="stub",
        raw_output={"diagnostics": diagnostics, "total_files": 2},
        exit_code=exit_code,
        duration_ms=10,
    )


def test_tsc_7_exit_code_2_with_diagnostics_is_scored(db_session):
    # TypeScript 7 exits 2 on plain type errors, where TypeScript 6 exited 1.
    audit, scoring_run, criterion = _setup(db_session)
    diagnostic = {"file": "a.ts", "line": 1, "column": 1, "code": "TS2345", "message": "m"}
    tool_result = _tsc_result(audit, 2, [diagnostic])
    db_session.add(tool_result)
    db_session.commit()

    score = normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result])

    assert score is not None
    assert score.value == 5.0


def test_tsc_exit_code_2_without_diagnostics_is_not_scored(db_session):
    # A tsc crash (TS5033: cannot write tsbuildinfo) exits 2 and reports no type error.
    audit, scoring_run, criterion = _setup(db_session)
    tool_result = _tsc_result(audit, 2, [])
    db_session.add(tool_result)
    db_session.commit()

    assert normalize_type_check_pass_rate(db_session, scoring_run, criterion, [tool_result]) is None
