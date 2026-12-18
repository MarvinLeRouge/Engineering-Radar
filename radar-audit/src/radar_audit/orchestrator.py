"""Planning and execution of a repository audit across all tool runners."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import structlog
from radar_core.db import persisted_id
from radar_core.enums import FindingStatus, HumanVerdict
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.links import FindingImprovementTaskLink
from radar_core.models.repository import Repository
from sqlmodel import Session, select
from sqlmodel.sql.expression import SelectOfScalar

from radar_audit.config import PortfolioConfig
from radar_audit.discovery import SubProject, discover_subprojects
from radar_audit.runner import RawToolOutput, ToolRunner
from radar_audit.scope import out_of_scope_paths
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_audit.worktree import compute_exclude_paths, compute_ignored_paths

log = structlog.get_logger("radar_audit.audit")
# exit_code recorded for a runner that raised instead of returning a result.
_CRASHED_EXIT_CODE = -1


def resolve_repository(session: Session, repo_path: Path, repo_name: str) -> Repository:
    """Return the Repository row for repo_path, creating it if it does not exist yet."""
    existing = session.exec(select(Repository).where(Repository.path == str(repo_path))).first()
    if existing is not None:
        return existing

    repository = Repository(name=repo_name, path=str(repo_path))
    session.add(repository)
    session.commit()
    session.refresh(repository)
    return repository


def get_commit_sha(repo_path: Path) -> str:
    """Return the HEAD commit SHA of the repository at repo_path."""
    result = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def is_dirty(repo_path: Path) -> bool:
    """Tell whether the repository at repo_path has uncommitted changes."""
    result = subprocess.run(
        ["git", "-C", str(repo_path), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    return bool(result.stdout.strip())


def get_or_create_audit(session: Session, repository: Repository) -> Audit:
    """Create an Audit for the repo's current HEAD, reusing an existing one for the same
    clean commit (the DB enforces at most one clean-commit Audit per repo via a unique
    index, see radar_core/src/radar_core/models/audit.py). Every dirty-checkout run gets
    its own new Audit row, since dirty state isn't reproducible/comparable across runs.
    """
    repo_path = Path(repository.path)
    commit_sha = get_commit_sha(repo_path)
    dirty = is_dirty(repo_path)

    if not dirty:
        existing = session.exec(
            select(Audit).where(
                Audit.repository_id == repository.id,
                Audit.commit_sha == commit_sha,
                Audit.is_dirty.is_(False),  # type: ignore[attr-defined]
            )
        ).first()
        if existing is not None:
            return existing

    audit = Audit(repository_id=persisted_id(repository), commit_sha=commit_sha, is_dirty=dirty)
    session.add(audit)
    session.commit()
    session.refresh(audit)
    return audit


@dataclass(frozen=True)
class AuditPlan:
    """The resolved repository location, audited subprojects and the paths no runner audits."""

    repository_name: str
    repository_path: Path
    subprojects: list[SubProject]
    # Linked git worktrees.
    exclude_paths: list[Path]
    # Git-ignored files and directories (tool caches, node_modules, build output).
    ignored_paths: list[Path]


def plan_audit(config: PortfolioConfig, repo_name: str) -> AuditPlan:
    """Resolve a repository's subprojects and excluded worktrees without running any tool."""
    repo_path = config.resolve_repo_path(repo_name)
    exclude_paths = compute_exclude_paths(repo_path)
    ignored_paths = compute_ignored_paths(repo_path)
    subprojects = [
        subproject
        for subproject in discover_subprojects(repo_path)
        if not _is_excluded(subproject.path, [*exclude_paths, *ignored_paths])
    ]
    return AuditPlan(
        repository_name=repo_name,
        repository_path=repo_path,
        subprojects=subprojects,
        exclude_paths=exclude_paths,
        ignored_paths=ignored_paths,
    )


def _is_excluded(path: Path, exclude_paths: list[Path]) -> bool:
    resolved = path.resolve()
    return any(resolved == excluded or excluded in resolved.parents for excluded in exclude_paths)


def _subproject_exclusions(target_path: Path, subprojects: list[SubProject]) -> list[Path]:
    """Every other subproject's path nested under `target_path`, so a runner scoped at
    `target_path` doesn't walk into a sibling subproject's files (e.g. a repo-root-scoped
    JS runner walking into a nested backend/ Python subproject). Never excludes
    `target_path` itself, even when another subproject shares that exact path (a
    colocated multi-stack subproject at the same physical directory).
    """
    resolved_target = target_path.resolve()
    exclusions: list[Path] = []
    for subproject in subprojects:
        resolved_subproject = subproject.path.resolve()
        if resolved_subproject == resolved_target:
            continue
        if resolved_target in resolved_subproject.parents:
            exclusions.append(resolved_subproject)
    return exclusions


@dataclass(frozen=True)
class PlannedRun:
    """One tool invocation to perform: the runner and the path it targets."""

    target_path: Path
    runner: ToolRunner


def planned_runs(plan: AuditPlan, runners: list[ToolRunner]) -> list[PlannedRun]:
    """The exact (target_path, runner) pairs execute_audit will invoke -- shared
    with the CLI's --dry-run preview so the two never drift out of sync (a
    repo-scope runner runs once per audit; a subproject-scope runner runs
    once per matching-stack physical target, even when several subprojects
    at the same path differ only by stack -- e.g. a PHP + JS monorepo with
    no folder separation).
    """
    runs: list[PlannedRun] = []
    repo_scope_done: set[str] = set()
    subproject_scope_done: set[tuple[Path, str]] = set()
    for subproject in plan.subprojects:
        for runner in runners:
            if runner.scope == "repo":
                if runner.tool_name in repo_scope_done:
                    continue
                repo_scope_done.add(runner.tool_name)
                runs.append(PlannedRun(plan.repository_path, runner))
            else:
                if subproject.stack not in runner.supported_stacks:
                    continue
                key = (subproject.path, runner.tool_name)
                if key in subproject_scope_done:
                    continue
                subproject_scope_done.add(key)
                runs.append(PlannedRun(subproject.path, runner))
    return runs


def execute_audit(
    session: Session,
    config: PortfolioConfig,
    repo_name: str,
    runners: list[ToolRunner],
) -> Audit:
    """Run every planned tool for a repository and persist the results under an Audit row."""
    plan = plan_audit(config, repo_name)
    start = time.monotonic()
    log.info("audit_started", repo=repo_name, subprojects=len(plan.subprojects))

    seed_taxonomy(session)
    repository = resolve_repository(session, plan.repository_path, repo_name)
    audit = get_or_create_audit(session, repository)

    # Every line logged until the audit ends carries its id, to follow one audit end to end.
    with structlog.contextvars.bound_contextvars(audit_id=audit.id):
        _cleanup_stale_tool_results(session, audit)
        tools_run = _run_planned_tools(session, audit, plan, runners)

        session.commit()
        session.refresh(audit)
        log.info(
            "audit_finished",
            repo=repo_name,
            tools_run=tools_run,
            duration_ms=int((time.monotonic() - start) * 1000),
        )
    return audit


def _cleanup_stale_tool_results(session: Session, audit: Audit) -> None:
    existing_results = session.exec(select(ToolResult).where(ToolResult.audit_id == audit.id)).all()
    if existing_results:
        # Subqueries, not lists of ids: SQLite caps bound parameters (32766) per statement.
        audit_result_ids = select(ToolResult.id).where(ToolResult.audit_id == audit.id)
        stale_findings = session.exec(
            select(Finding).where(Finding.tool_result_id.in_(audit_result_ids))  # type: ignore[union-attr]
        ).all()
        findings_to_delete = _detach_human_set_findings(session, stale_findings)
        # Detached findings no longer point at this audit's results, so this keeps only the rest.
        session.flush()
        stale_finding_ids = select(Finding.id).where(
            Finding.tool_result_id.in_(audit_result_ids)  # type: ignore[union-attr]
        )
        _delete_dependents(session, stale_finding_ids)
        session.flush()
        for finding in findings_to_delete:
            session.delete(finding)
        session.flush()
    for result in existing_results:
        session.delete(result)


def _detach_human_set_findings(
    session: Session, stale_findings: Sequence[Finding]
) -> list[Finding]:
    """Split stale_findings into those safe to delete now and those to merely detach.

    A human-set status/verdict must survive this rerun: run and score commit in
    separate sessions, so by the time score_repository's own carry-forward looks
    for it, it is too late if this cleanup already deleted the only copy. Detach
    these findings from the ToolResult about to be deleted instead of deleting
    them -- score_repository's own wipe-and-recreate (scoped by scoring_run_id)
    still finds and cleans them up, but only after reading their verdict for the
    fingerprint-based carry-forward (radar_audit.scoring._collect_carried_verdicts).
    """
    findings_to_delete = []
    for finding in stale_findings:
        if finding.status != FindingStatus.OPEN or finding.human_verdict != HumanVerdict.UNREVIEWED:
            finding.tool_result_id = None
            session.add(finding)
        else:
            findings_to_delete.append(finding)
    return findings_to_delete


def _delete_dependents(
    session: Session, stale_finding_ids: SelectOfScalar[int] | SelectOfScalar[None]
) -> None:
    stale_recommendations = session.exec(
        select(Recommendation).where(Recommendation.finding_id.in_(stale_finding_ids))  # type: ignore[attr-defined]
    ).all()
    for recommendation in stale_recommendations:
        session.delete(recommendation)
    stale_task_links = session.exec(
        select(FindingImprovementTaskLink).where(
            FindingImprovementTaskLink.finding_id.in_(stale_finding_ids)  # type: ignore[attr-defined]
        )
    ).all()
    for task_link in stale_task_links:
        session.delete(task_link)


def _run_planned_tools(
    session: Session, audit: Audit, plan: AuditPlan, runners: list[ToolRunner]
) -> int:
    runs = planned_runs(plan, runners)
    for run in runs:
        repo_exclusions = plan.exclude_paths + plan.ignored_paths
        if run.runner.scope == "subproject":
            run_exclude_paths = repo_exclusions + _subproject_exclusions(
                run.target_path, plan.subprojects
            )
        else:
            run_exclude_paths = repo_exclusions
        # Optional attribute: only runners whose criterion skips tests/migrations declare it.
        zones: frozenset[str] = getattr(run.runner, "excluded_zones", frozenset())
        run_exclude_paths = run_exclude_paths + out_of_scope_paths(run.target_path, zones)
        raw = _run_tool_safely(run.runner, run.target_path, run_exclude_paths)
        subproject_path = _relative_subproject_path(run.target_path, plan.repository_path)
        if raw.exit_code != _CRASHED_EXIT_CODE:
            log.info(
                "tool_finished",
                tool=run.runner.tool_name,
                subproject=subproject_path,
                exit_code=raw.exit_code,
                duration_ms=raw.duration_ms,
            )
        session.add(
            ToolResult(
                audit_id=persisted_id(audit),
                subproject_path=subproject_path,
                tool_name=run.runner.tool_name,
                tool_version=run.runner.tool_version,
                command=raw.command,
                raw_output=raw.raw_output,
                exit_code=raw.exit_code,
                duration_ms=raw.duration_ms,
            )
        )
    return len(runs)


def _relative_subproject_path(target_path: Path, repository_path: Path) -> str:
    resolved_target = target_path.resolve()
    resolved_repo = repository_path.resolve()
    if resolved_target == resolved_repo:
        return "."
    return str(resolved_target.relative_to(resolved_repo))


def _run_tool_safely(
    runner: ToolRunner, target_path: Path, exclude_paths: list[Path]
) -> RawToolOutput:
    start = time.monotonic()
    try:
        return runner.run(target_path, exclude_paths)
    except Exception as exc:  # noqa: BLE001 - a tool crash must persist as evidence, never abort the audit
        log.error("tool_crashed", tool=runner.tool_name, target=str(target_path), error=str(exc))
        return RawToolOutput(
            command=f"{runner.tool_name} (crashed)",
            raw_output={"error": str(exc)},
            exit_code=_CRASHED_EXIT_CODE,
            # The time spent before the crash (a whole timeout, for one) is real audit time.
            duration_ms=int((time.monotonic() - start) * 1000),
        )
