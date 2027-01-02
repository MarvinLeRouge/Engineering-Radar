"""Typer command-line interface for radar-audit (run, score and report commands)."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from subprocess import CalledProcessError

import sentry_sdk
import typer
from radar_core.badge import score_out_of_100
from radar_core.db import get_engine, get_session
from radar_core.observability import configure_logging, init_error_tracking
from radar_core.publishing import PublishError, publish_scoring_run
from sqlmodel import Session

from radar_audit.config import PortfolioConfig, PortfolioConfigError, load_portfolio_config
from radar_audit.orchestrator import AuditPlan, execute_audit, plan_audit, planned_runs
from radar_audit.report import (
    NoScoringRunFoundError,
    get_latest_scoring_run,
    render_report,
    write_report,
)
from radar_audit.runner import ToolRunner
from radar_audit.runners.actionlint_runner import ActionlintRunner
from radar_audit.runners.ci_workflow_runner import CiWorkflowRunner
from radar_audit.runners.composer_audit_runner import ComposerAuditRunner
from radar_audit.runners.dependency_cruiser_runner import DependencyCruiserRunner
from radar_audit.runners.design_doc_runner import DesignDocRunner
from radar_audit.runners.docvet_runner import DocvetRunner
from radar_audit.runners.eslint_complexity_runner import EslintComplexityRunner
from radar_audit.runners.eslint_lint_runner import EslintLintRunner
from radar_audit.runners.git_churn_runner import GitChurnRunner
from radar_audit.runners.gitleaks_runner import GitleaksRunner
from radar_audit.runners.hadolint_runner import HadolintRunner
from radar_audit.runners.http_observatory_runner import HttpObservatoryRunner
from radar_audit.runners.integration_test_runner import IntegrationTestRunner
from radar_audit.runners.jscpd_runner import JscpdRunner
from radar_audit.runners.knip_runner import KnipRunner
from radar_audit.runners.mypy_runner import MypyRunner
from radar_audit.runners.pest_runner import PestRunner
from radar_audit.runners.phpdoc_checker_runner import PhpdocCheckerRunner
from radar_audit.runners.phpmd_complexity_runner import PhpmdComplexityRunner
from radar_audit.runners.phpstan_runner import PhpstanRunner
from radar_audit.runners.pint_runner import PintRunner
from radar_audit.runners.pip_audit_runner import PipAuditRunner
from radar_audit.runners.playwright_presence_runner import PlaywrightPresenceRunner
from radar_audit.runners.pnpm_audit_runner import PnpmAuditRunner
from radar_audit.runners.precommit_gate_runner import PreCommitGateRunner
from radar_audit.runners.pydeps_runner import PydepsRunner
from radar_audit.runners.pytest_coverage_runner import PytestCoverageRunner
from radar_audit.runners.radon_complexity_runner import RadonComplexityRunner
from radar_audit.runners.radon_module_size_runner import RadonModuleSizeRunner
from radar_audit.runners.route_auth_runner import RouteAuthRunner
from radar_audit.runners.ruff_runner import RuffRunner
from radar_audit.runners.semgrep_runner import SemgrepRunner
from radar_audit.runners.static_loc_runner import StaticLocRunner
from radar_audit.runners.trivy_image_runner import TrivyImageRunner
from radar_audit.runners.typescript_runner import TypeScriptRunner
from radar_audit.runners.vitest_runner import VitestRunner
from radar_audit.runners.vulture_runner import VultureRunner
from radar_audit.scoring import (
    NoAuditFoundError,
    RepositoryNotFoundError,
    get_repository_by_name,
    score_repository,
)

app = typer.Typer()

DEFAULT_PORTFOLIO_YAML = Path(__file__).resolve().parents[2] / "portfolio.yaml"
DEFAULT_REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports"
DEFAULT_RUNNERS: list[ToolRunner] = [
    DependencyCruiserRunner(),
    PydepsRunner(),
    DesignDocRunner(),
    RadonModuleSizeRunner(),
    StaticLocRunner(),
    RuffRunner(),
    EslintLintRunner(),
    PintRunner(),
    MypyRunner(),
    TypeScriptRunner(),
    PhpstanRunner(),
    RadonComplexityRunner(),
    EslintComplexityRunner(),
    PhpmdComplexityRunner(),
    GitChurnRunner(),
    VultureRunner(),
    PreCommitGateRunner(),
    JscpdRunner(),
    KnipRunner(),
    DocvetRunner(),
    PhpdocCheckerRunner(),
    PytestCoverageRunner(),
    VitestRunner(),
    PestRunner(),
    IntegrationTestRunner(),
    CiWorkflowRunner(),
    PlaywrightPresenceRunner(),
    PipAuditRunner(),
    PnpmAuditRunner(),
    ComposerAuditRunner(),
    GitleaksRunner(),
    SemgrepRunner(),
    RouteAuthRunner(),
    TrivyImageRunner(),
    HadolintRunner(),
    ActionlintRunner(),
]
# Runners sending requests to the deployed application, added by --allow-live-checks (ADR 0016).
LIVE_RUNNERS: list[ToolRunner] = [HttpObservatoryRunner()]


class MissingDatabaseUrlError(RuntimeError):
    """Raised when RADAR_DATABASE_URL is not set for a real (non-dry-run) audit."""


def _database_url() -> str:
    url = os.environ.get("RADAR_DATABASE_URL")
    if not url:
        raise MissingDatabaseUrlError(
            "RADAR_DATABASE_URL must be set explicitly; radar-audit never assumes "
            "a default database location."
        )
    return url


_EXPECTED_ERRORS = (
    MissingDatabaseUrlError,
    PortfolioConfigError,
    FileNotFoundError,
    CalledProcessError,
    RepositoryNotFoundError,
    NoAuditFoundError,
    NoScoringRunFoundError,
    PublishError,
)

# Failures that belong to one repository: the batch reports them and moves on.
_BATCH_ERRORS = (
    FileNotFoundError,
    CalledProcessError,
    RepositoryNotFoundError,
    NoAuditFoundError,
)


@app.callback(invoke_without_command=True)
def main() -> None:
    """Radar-audit: tool orchestration engine for Engineering-Radar."""
    pass


_REPO_NAMES_ARGUMENT = typer.Argument(None, help="Repository names from portfolio.yaml")
_ALL_OPTION = typer.Option(False, "--all", help="Every repository in portfolio.yaml")
_LIVE_OPTION = typer.Option(
    False, "--allow-live-checks", help="Also send requests to each repository's deployed site"
)
_CONFIG_OPTION = typer.Option(DEFAULT_PORTFOLIO_YAML, "--config", help="Path to portfolio.yaml")


@app.command()
def run(
    repo_names: list[str] | None = _REPO_NAMES_ARGUMENT,
    all_repos: bool = _ALL_OPTION,
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Print the audit plan without executing anything"
    ),
    allow_live_checks: bool = _LIVE_OPTION,
    config_path: Path = _CONFIG_OPTION,
) -> None:
    """Run the tool audits of the given repositories in turn, or print the plans with --dry-run."""
    runners = _runners(allow_live_checks)
    _batch(repo_names, all_repos, config_path, dry_run, runners=runners, do_score=False)


@app.command()
def score(
    repo_names: list[str] | None = _REPO_NAMES_ARGUMENT,
    all_repos: bool = _ALL_OPTION,
    config_path: Path = _CONFIG_OPTION,
) -> None:
    """Compute and persist the scoring run of each given repository's latest audit, in turn."""
    _batch(repo_names, all_repos, config_path, False, runners=None, do_score=True)


@app.command()
def audit(
    repo_names: list[str] | None = _REPO_NAMES_ARGUMENT,
    all_repos: bool = _ALL_OPTION,
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the audit plans, score nothing"),
    allow_live_checks: bool = _LIVE_OPTION,
    config_path: Path = _CONFIG_OPTION,
) -> None:
    """Run every given repository's audit, then score each one whose run succeeded."""
    runners = _runners(allow_live_checks)
    _batch(repo_names, all_repos, config_path, dry_run, runners=runners, do_score=True)


def _runners(allow_live_checks: bool) -> list[ToolRunner]:
    return [*DEFAULT_RUNNERS, *LIVE_RUNNERS] if allow_live_checks else DEFAULT_RUNNERS


def _batch(
    repo_names: list[str] | None,
    all_repos: bool,
    config_path: Path,
    dry_run: bool,
    *,
    runners: list[ToolRunner] | None,
    do_score: bool,
) -> None:
    """Audit with `runners` (None: no audit), then score if asked, or only print the plans."""
    if all_repos == bool(repo_names):
        raise typer.BadParameter("Provide repository names or use --all, not both")

    try:
        config = load_portfolio_config(config_path) if runners is not None or all_repos else None
        names = _batch_names(config, repo_names or [], all_repos)
        if dry_run:
            # dry runs exist only where audits run
            assert config is not None and runners is not None
            for name in names:
                _print_plan(plan_audit(config, name), runners)
            return
        outcomes = _execute_batch(config, names, runners=runners, do_score=do_score)
    except _EXPECTED_ERRORS as exc:
        typer.secho(f"Error: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(1) from exc

    _report_outcomes(outcomes)


def _batch_names(
    config: PortfolioConfig | None, repo_names: list[str], all_repos: bool
) -> list[str]:
    if config is None:
        # Scoring only reads the database: a repository audited earlier is scored
        # even if portfolio.yaml no longer lists it (an unknown name fails per repository).
        return list(dict.fromkeys(repo_names))
    return _resolve_repo_names(config, repo_names, all_repos)


def _execute_batch(
    config: PortfolioConfig | None,
    names: list[str],
    *,
    runners: list[ToolRunner] | None,
    do_score: bool,
) -> dict[str, _RepoOutcome]:
    engine = get_engine(_database_url())
    session = get_session(engine)
    try:
        outcomes = {name: _RepoOutcome(score_requested=do_score) for name in names}
        if runners is not None:
            assert config is not None  # loaded whenever audits run
            _run_all(session, config, outcomes, runners)
        if do_score:
            _score_all(session, outcomes)
        return outcomes
    finally:
        session.close()
        engine.dispose()


def _run_all(
    session: Session,
    config: PortfolioConfig,
    outcomes: dict[str, _RepoOutcome],
    runners: list[ToolRunner],
) -> None:
    for name, outcome in outcomes.items():
        audited = _attempt(session, name, partial(execute_audit, session, config, name, runners))
        outcome.run = audited is not None


def _score_all(session: Session, outcomes: dict[str, _RepoOutcome]) -> None:
    for name, outcome in outcomes.items():
        if outcome.run is False:
            continue
        scoring_run = _attempt(session, name, partial(score_repository, session, name))
        outcome.score = scoring_run is not None
        if scoring_run is not None:
            outcome.global_score = scoring_run.global_score


def _report_outcomes(outcomes: dict[str, _RepoOutcome]) -> None:
    if len(outcomes) > 1:
        for name, outcome in outcomes.items():
            typer.echo(f"{name}: {outcome.summary()}")
    if any(outcome.failed for outcome in outcomes.values()):
        raise typer.Exit(1)


def _resolve_repo_names(
    config: PortfolioConfig, repo_names: list[str], all_repos: bool
) -> list[str]:
    if all_repos:
        return list(config.repositories)
    names = list(dict.fromkeys(repo_names))
    unknown = [name for name in names if name not in config.repositories]
    if unknown:
        raise PortfolioConfigError(f"Not listed in portfolio.yaml: {', '.join(unknown)}")
    return names


@dataclass
class _RepoOutcome:
    score_requested: bool
    run: bool | None = None
    score: bool | None = None
    global_score: float | None = None

    @property
    def failed(self) -> bool:
        return self.run is False or self.score is False

    def summary(self) -> str:
        parts = []
        if self.run is not None:
            parts.append(f"run {'ok' if self.run else 'failed'}")
        if self.score is not None:
            score_text = (
                score_out_of_100(self.global_score) if self.global_score is not None else "ok"
            )
            parts.append(f"score {score_text if self.score else 'failed'}")
        elif self.run is False and self.score_requested:
            parts.append("not scored")
        return ", ".join(parts)


def _attempt[T](session: Session, repo_name: str, step: Callable[[], T]) -> T | None:
    """Run one repository's step; an expected failure is reported and the batch goes on."""
    try:
        return step()
    except _BATCH_ERRORS as exc:
        session.rollback()
        typer.secho(f"Error: {repo_name}: {exc}", err=True, fg=typer.colors.RED)
        return None


def _print_plan(plan: AuditPlan, runners: list[ToolRunner]) -> None:
    typer.echo(f"Repository: {plan.repository_name} ({plan.repository_path})")
    typer.echo(f"Excluded worktrees: {[str(p) for p in plan.exclude_paths]}")
    typer.echo(f"Excluded git-ignored paths: {len(plan.ignored_paths)}")
    for subproject in plan.subprojects:
        typer.echo(f"  subproject: {subproject.path} [{subproject.stack}]")
    for run in planned_runs(plan, runners):
        typer.echo(f"  {run.target_path}: would run: {run.runner.tool_name}")


@app.command()
def report(
    repo_name: str = typer.Argument(..., help="Repository name (must already have a score)"),
    output_dir: Path = typer.Option(  # noqa: B008
        DEFAULT_REPORTS_DIR, "--output-dir", help="Directory to write the report into"
    ),
) -> None:
    """Render a repository's latest score as a Markdown report and write it to disk."""
    try:
        engine = get_engine(_database_url())
        session = get_session(engine)
        try:
            markdown = render_report(session, repo_name)
            written_path = write_report(markdown, repo_name, output_dir)
            typer.echo(f"Report written to {written_path}")
        finally:
            session.close()
            engine.dispose()
    except _EXPECTED_ERRORS as exc:
        typer.secho(f"Error: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(1) from exc


@app.command()
def publish(
    repo_name: str = typer.Argument(..., help="Repository name (must already have a score)"),
) -> None:
    """Send a repository's latest global and category scores to radar-online."""
    try:
        engine = get_engine(_database_url())
        session = get_session(engine)
        try:
            repository = get_repository_by_name(session, repo_name)
            assert repository.id is not None
            scoring_run = get_latest_scoring_run(session, repository.id, repository.name)
            typer.echo(f"Published: {publish_scoring_run(session, scoring_run)}")
        finally:
            session.close()
            engine.dispose()
    except _EXPECTED_ERRORS as exc:
        typer.secho(f"Error: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(1) from exc


def entrypoint() -> None:
    """Console-script entry point: run the CLI, reporting unexpected crashes to Sentry."""
    configure_logging()
    init_error_tracking()
    try:
        app()
    # Typer swaps sys.excepthook on every call, so Sentry's own hook never fires.
    except Exception:
        sentry_sdk.capture_exception()
        raise


if __name__ == "__main__":
    entrypoint()
