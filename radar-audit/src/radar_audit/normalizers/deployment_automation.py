"""Normalizer scoring deployment automation from CI workflows that push to a registry."""

# radar-audit/src/radar_audit/normalizers/deployment_automation.py
from __future__ import annotations

from pathlib import Path

import yaml
from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, ScoreLevel
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.deployment import find_prod_compose
from radar_audit.normalizers.shared import (
    add_repo_level_finding,
    get_repository_path,
    save_criterion_score,
)

# Any workflow name counts (the portfolio uses build-push-deploy.yml): the evidence is
# the registry push itself. A workflow only counts as a deployment attempt without one
# when it builds an image or its name says deploy, release or push.
_WORKFLOW_SUFFIXES = frozenset({".yml", ".yaml"})
_DEPLOY_NAME_HINTS = ("deploy", "release", "push")
_NO_LONG_LIVED_SERVICE_NA_REASON = (
    "No production compose file found (no long-lived service to deploy)"
)


def normalize_deployment_automation(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score deployment automation by whether a CI workflow pushes images to a registry."""
    target_path = get_repository_path(session, scoring_run)
    workflows_dir = target_path / ".github" / "workflows"
    if not workflows_dir.is_dir():
        return None

    # Same long-lived-service signal as criteria 7.2 (D11) and 9.3.
    if find_prod_compose(target_path) is None:
        return _save_na_score(session, scoring_run, criterion)

    value = _score_workflows(session, scoring_run, criterion, workflows_dir)
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _save_na_score(session: Session, scoring_run: ScoringRun, criterion: Criterion) -> Score:
    score = Score(
        scoring_run_id=persisted_id(scoring_run),
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=0.0,
        confidence=Confidence.HIGH,
        na_reason=_NO_LONG_LIVED_SERVICE_NA_REASON,
    )
    session.add(score)
    session.commit()
    session.refresh(score)
    return score


def _score_workflows(
    session: Session, scoring_run: ScoringRun, criterion: Criterion, workflows_dir: Path
) -> float:
    parsed = _parse_workflows(workflows_dir)
    if any(_is_wired_to_registry_push(data) for data in parsed.values()):
        return 10.0
    candidates = [p for p, data in parsed.items() if _looks_like_deployment(p, data)]
    if not candidates:
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.MEDIUM,
            "No deployment workflow found in .github/workflows",
            "Add a workflow (for example build-push-deploy.yml) that builds and pushes "
            "the container image to a registry.",
            "no-deployment-workflow",
        )
        return 0.0
    names = ", ".join(sorted(p.name for p in candidates))
    add_repo_level_finding(
        session,
        scoring_run,
        criterion,
        FindingSeverity.LOW,
        f"Deployment workflow ({names}) never pushes an image to a registry",
        "Add a docker/build-push-action step with push enabled, or a docker push step.",
        "deployment-workflow-not-pushing",
    )
    return 5.0


def _parse_workflows(workflows_dir: Path) -> dict[Path, dict[str, object] | None]:
    """Each workflow file, in name order, with its parsed content (None when unreadable)."""
    workflows = sorted(
        p for p in workflows_dir.iterdir() if p.is_file() and p.suffix in _WORKFLOW_SUFFIXES
    )
    return {p: _load_workflow(p) for p in workflows}


def _load_workflow(workflow_path: Path) -> dict[str, object] | None:
    try:
        data = yaml.safe_load(workflow_path.read_text())
    except yaml.YAMLError, OSError, UnicodeDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _steps(data: dict[str, object] | None) -> list[dict[str, object]]:
    jobs = data.get("jobs") if data else None
    if not isinstance(jobs, dict):
        return []
    return [
        step
        for job in jobs.values()
        if isinstance(job, dict)
        for step in job.get("steps") or []
        if isinstance(step, dict)
    ]


def _looks_like_deployment(workflow_path: Path, data: dict[str, object] | None) -> bool:
    builds_image = any(
        str(step.get("uses", "")).startswith("docker/build-push-action") for step in _steps(data)
    )
    return builds_image or any(hint in workflow_path.stem.lower() for hint in _DEPLOY_NAME_HINTS)


def _is_wired_to_registry_push(data: dict[str, object] | None) -> bool:
    return any(_step_pushes_to_registry(step) for step in _steps(data))


def _step_pushes_to_registry(step: dict[str, object]) -> bool:
    uses = step.get("uses")
    if isinstance(uses, str) and uses.startswith("docker/build-push-action"):
        with_block = step.get("with")
        if isinstance(with_block, dict) and _is_push_enabled(with_block.get("push")):
            return True
    run = step.get("run")
    return isinstance(run, str) and "docker push" in run


def _is_push_enabled(push_value: object) -> bool:
    """Tell whether a build-push-action `push:` value wires the step to a registry push.

    A literal YAML boolean `true` is the simplest case. The common real-world
    conditional-push idiom sets `push` to a GitHub Actions expression string, such as
    `push: ${{ github.event_name != 'pull_request' }}`, or to a quoted string `"true"`.
    We cannot evaluate a GitHub Actions expression, but its presence on `push` is the
    standard conditional-push pattern and counts as wired.
    """
    if push_value is True:
        return True
    if isinstance(push_value, str):
        stripped = push_value.strip()
        return stripped.lower() == "true" or stripped.startswith("${{")
    return False
