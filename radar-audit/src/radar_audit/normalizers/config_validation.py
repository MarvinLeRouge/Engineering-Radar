"""Normalizer scoring how environment variables are checked when the application starts."""

from __future__ import annotations

from radar_core.enums import Confidence, FindingSeverity
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.environment_reads import (
    has_manual_check,
    has_schema,
    reads_environment,
    startup_sources,
)
from radar_audit.normalizers.shared import (
    add_repo_level_finding,
    get_repository_path,
    save_criterion_score,
    save_na_score,
)

_SCHEMA_VALUE = 10.0
_MANUAL_VALUE = 5.0
_NONE_VALUE = 0.0
_NO_VARIABLE_NA_REASON = "No environment variable read by the application"


def normalize_config_validation(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score 10 with a schema, 5 with checks written by hand, 0 without any.

    shortcut: the best evidence of the repository wins, so a service without a schema can hide
    behind another one; score each subproject if that happens.
    """
    target_path = get_repository_path(session, scoring_run)
    sources = [source for source in startup_sources(target_path) if reads_environment(source)]
    if not sources:
        return save_na_score(session, scoring_run, criterion, _NO_VARIABLE_NA_REASON)

    if any(has_schema(source) for source in sources):
        value = _SCHEMA_VALUE
    else:
        checked = any(has_manual_check(source) for source in sources)
        value = _MANUAL_VALUE if checked else _NONE_VALUE
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.LOW if checked else FindingSeverity.MEDIUM,
            "Environment variables are checked one by one, without a schema"
            if checked
            else "No check of the environment variables found",
            "Declare every variable in a schema checked when the application starts (Pydantic "
            "Settings for Python, zod or envalid for JavaScript), or stop at startup with a "
            "clear message when a required one is missing.",
            "no-config-schema",
        )
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)
