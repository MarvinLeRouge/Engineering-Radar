"""7.3, 8.2 and 12.1 refer to the criterion that scores their evidence (ADR 0015)."""

import pytest
from radar_audit.scoring import score_repository
from radar_core.enums import ScoreLevel
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Category, Criterion
from radar_core.models.repository import Repository
from radar_core.models.scoring import Score
from sqlmodel import select


@pytest.fixture
def scored(db_session, tmp_path):
    """Scores by (category, criterion): a poor Dockerfile, a secret and no design doc."""
    (tmp_path / "README.md").write_text("# Project\n\n## Installation\n\nRun it.\n")
    repository = Repository(name="repo", path=str(tmp_path))
    db_session.add(repository)
    db_session.commit()
    audit = Audit(repository_id=repository.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    hadolint = {"code": "DL3008", "level": "warning", "line": 1, "message": "pin versions"}
    secret = {"rule": "github-pat", "match": "hidden", "file": "app.py", "line": 1}
    for tool_name, raw_output in [
        ("hadolint", {"dockerfiles": [{"path": "Dockerfile", "findings": [hadolint]}]}),
        ("gitleaks", {"findings": [secret]}),
        ("design-doc-presence", {"found_path": None, "non_blank_lines": 0}),
    ]:
        db_session.add(
            ToolResult(
                audit_id=audit.id,
                subproject_path=".",
                tool_name=tool_name,
                tool_version="1",
                command="stub",
                raw_output=raw_output,
                exit_code=0,
                duration_ms=1,
            )
        )
    db_session.commit()
    scoring_run = score_repository(db_session, "repo")
    rows = db_session.exec(
        select(Category.name, Criterion.name, Score)
        .join(Criterion, Criterion.category_id == Category.id)
        .join(Score, Score.criterion_id == Criterion.id)
        .where(Score.scoring_run_id == scoring_run.id)
    ).all()
    return {(category, criterion): score for category, criterion, score in rows}


REFERRING = [
    (
        ("DevOps / CI-CD", "Container build hardening"),
        ("Security", "Dockerfile hardening"),
        "scored once, under 4.5 Dockerfile hardening",
    ),
    (
        ("Documentation", "Architecture documentation"),
        ("Architecture & design", "Architectural documentation present"),
        "scored once, under 1.2 Architectural documentation present",
    ),
    (
        ("Configuration management", "Secrets never hardcoded"),
        ("Security", "Secrets in tracked history"),
        "scored once, under 4.2 Secrets in tracked history",
    ),
]


@pytest.mark.parametrize(("referring", "scoring", "reason"), REFERRING)
def test_the_evidence_is_only_scored_under_the_criterion_referred_to(
    db_session, scored, referring, scoring, reason
):
    assert scored[referring].na_reason == reason
    assert scored[scoring].na_reason is None
    assert scored[scoring].value < 10.0

    finding_criteria = {f.criterion_id for f in db_session.exec(select(Finding)).all()}
    assert scored[referring].criterion_id not in finding_criteria
    assert scored[scoring].criterion_id in finding_criteria


def test_a_referring_criterion_has_no_weight_in_its_category(db_session, scored):
    documentation = db_session.exec(
        select(Score)
        .join(Category, Category.id == Score.category_id)
        .where(Score.level == ScoreLevel.CATEGORY, Category.name == "Documentation")
    ).one()

    readme = scored[("Documentation", "README completeness")]
    assert readme.value > 0
    assert scored[("Documentation", "API documentation")].na_reason is not None
    assert documentation.value == pytest.approx(readme.value)
