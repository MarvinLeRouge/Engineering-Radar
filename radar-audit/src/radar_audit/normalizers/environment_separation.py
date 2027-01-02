"""Normalizer scoring the environment file templates of a repository."""

from __future__ import annotations

import re
from pathlib import Path

from radar_core.enums import Confidence, FindingSeverity
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.deployment import find_prod_compose
from radar_audit.normalizers.environment_reads import (
    reads_build_time_environment,
    reads_environment,
    startup_sources,
)
from radar_audit.normalizers.shared import (
    add_repo_level_finding,
    get_repository_path,
    iter_source_files,
    save_criterion_score,
    save_na_score,
)
from radar_audit.scope import is_test_path

_TEMPLATE_EXTENSIONS = frozenset({".example", ".sample", ".template", ".dist"})
# ".env.example", "app.env.example", ".env.prod.example"
_TEMPLATE_NAME = re.compile(r"([\w-]*)\.env((?:[.-]\w+)*)\.\w+")
_TEST_WORDS = frozenset({"test", "testing", "e2e", "ci"})
_LOCAL_WORDS = frozenset({"local", "dev", "development"})
_LOCAL, _PRODUCTION = "local", "production"

_SEPARATED_VALUE = 10.0
_PARTIAL_VALUE = 5.0
_NONE_VALUE = 0.0
_NO_CONFIGURATION_NA_REASON = "No environment variable read and no environment file template"


def normalize_environment_separation(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score the templates: a local and a production one if deployed, any one otherwise."""
    target_path = get_repository_path(session, scoring_run)
    kinds = _template_kinds(target_path)
    if not kinds and not _has_configuration(target_path):
        return save_na_score(session, scoring_run, criterion, _NO_CONFIGURATION_NA_REASON)

    deployed = find_prod_compose(target_path) is not None
    missing = {_LOCAL, _PRODUCTION} - kinds if deployed or not kinds else set()
    if not missing:
        value = _SEPARATED_VALUE
    else:
        value = _PARTIAL_VALUE if kinds else _NONE_VALUE
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.LOW if kinds else FindingSeverity.MEDIUM,
            f"No {missing.pop()} environment file template"
            if kinds
            else "No environment file template",
            "Commit a template without real values for each environment: .env.example for local "
            "development and, for a deployed application, app.env.example and "
            "secrets.env.example (or .env.prod.example) for production.",
            "missing-environment-template",
        )
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _has_configuration(target_path: Path) -> bool:
    return any(
        reads_environment(source) or reads_build_time_environment(source)
        for source in startup_sources(target_path)
    )


def _template_kinds(target_path: Path) -> set[str]:
    kinds = set()
    for file_path in iter_source_files(target_path, _TEMPLATE_EXTENSIONS):
        match = _TEMPLATE_NAME.fullmatch(file_path.name)
        if match is None or is_test_path(str(file_path.relative_to(target_path))):
            continue
        words = set(re.split(r"[._-]+", f"{match[1]}{match[2]}".lower())) - {""}
        if words & _TEST_WORDS:
            continue
        named_for_production = match[1] or any(word.startswith("prod") for word in words)
        kinds.add(_PRODUCTION if named_for_production and not words & _LOCAL_WORDS else _LOCAL)
    return kinds
