"""Normalizer scoring integration tests: API route groups reached, else the file ratio."""

from __future__ import annotations

from collections import Counter
from typing import Any

from radar_core.enums import Confidence, FindingSeverity
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import add_repo_level_finding, save_criterion_score

_BAND_UPPER_BOUNDS = (0.0, 10.0, 25.0, 50.0)
_ROUTE_BAND_UPPER_BOUNDS = (0.0, 25.0, 50.0, 75.0)
_BAND_VALUES = (0.0, 4.0, 6.0, 8.0)
_LISTED_GROUPS = 10
_SIGNAL_LABELS = {
    "directory": "directory",
    "name": "name",
    "marker": "marker",
    "real-database": "real database",
    "http-client": "HTTP client",
}


def normalize_integration_tests(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score the share of API route groups integration tests reach; a repository without
    API routes is scored on the ratio of integration to total backend test files."""
    relevant = [
        r for r in tool_results if r.tool_name == "integration-test-heuristic" and r.exit_code == 0
    ]
    if not relevant:
        return None

    tool_result = relevant[0]
    total = tool_result.raw_output.get("total_test_files", 0)
    if total == 0:
        # No backend test files: no tests at all is carried by 3.1, and a repo whose only
        # tests are frontend or e2e has no backend for integration tests to exercise.
        return None

    groups = tool_result.raw_output.get("route_groups") or []
    if groups:
        reached = tool_result.raw_output.get("reached_route_groups") or []
        return _score_route_coverage(session, scoring_run, criterion, groups, reached)

    return _score_file_ratio(session, scoring_run, criterion, tool_result.raw_output, total)


def _score_file_ratio(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    raw_output: dict[str, Any],
    total: int,
) -> Score:
    integration = raw_output.get("integration_test_files", 0)
    ratio_percent = (integration / total) * 100
    value = _band(ratio_percent, _BAND_UPPER_BOUNDS)
    if value < 10.0:
        target = next(bound for bound in _BAND_UPPER_BOUNDS if ratio_percent <= bound)
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.MEDIUM if integration == 0 else FindingSeverity.LOW,
            _description(integration, total, ratio_percent, raw_output),
            "Add integration tests exercising real components together; the next band "
            f"starts above {target:.0f}% of test files (above 50% scores 10).",
            "integration-test-ratio-below-target",
        )

    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _score_route_coverage(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    groups: list[str],
    reached: list[str],
) -> Score:
    share = len(reached) / len(groups) * 100
    value = _band(share, _ROUTE_BAND_UPPER_BOUNDS)
    if value < 10.0:
        missing = [f"/{group}" for group in groups if group not in reached]
        listed = ", ".join(missing[:_LISTED_GROUPS])
        if len(missing) > _LISTED_GROUPS:
            listed += f" and {len(missing) - _LISTED_GROUPS} more"
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.MEDIUM if not reached else FindingSeverity.LOW,
            f"{len(reached)} of {len(groups)} API route groups reached by an integration "
            f"test ({share:.0f}%); not reached: {listed}",
            f"Add an integration test calling {listed} against a real database or an unmocked "
            "app; above 75% of route groups reached scores 10.",
            "api-route-groups-unreached",
        )
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _band(percent: float, upper_bounds: tuple[float, ...]) -> float:
    """Band a percentage: up to the first bound scores 0, then 4, 6, 8, and 10 above the last.

    File ratio bounds 0/10/25/50% (spec §3.4); route group bounds 0/25/50/75%, set on the
    eight API repositories of the portfolio (FEAT-055).
    """
    for bound, value in zip(upper_bounds, _BAND_VALUES, strict=True):
        if percent <= bound:
            return value
    return 10.0


def _description(
    integration: int, total: int, ratio_percent: float, raw_output: dict[str, Any]
) -> str:
    text = (
        f"{integration} of {total} backend test files are integration tests ({ratio_percent:.0f}%)"
    )
    return (
        text
        + _left_out_text(raw_output.get("excluded") or {})
        + _signal_breakdown(raw_output.get("files", []))
    )


def _left_out_text(excluded: dict[str, int]) -> str:
    left_out = [
        f"{count} {label}"
        for label, count in (
            ("frontend", excluded.get("frontend", 0)),
            ("e2e/smoke", excluded.get("e2e_or_smoke", 0)),
        )
        if count
    ]
    if not left_out:
        return ""
    noun = "file" if sum(excluded.values()) == 1 else "files"
    return f", {' and '.join(left_out)} {noun} left out"


def _signal_breakdown(files: list[dict[str, Any]]) -> str:
    signals = Counter(f.get("signal") for f in files if f.get("signal"))
    if not signals:
        return ""
    breakdown = ", ".join(
        f"{signals[key]} {label}" for key, label in _SIGNAL_LABELS.items() if signals[key]
    )
    return f" (by signal: {breakdown})"
