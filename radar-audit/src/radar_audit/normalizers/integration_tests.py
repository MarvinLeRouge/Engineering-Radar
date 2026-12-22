"""Normalizer scoring integration test presence from test file heuristics."""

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
    """Score integration test presence from the ratio of integration to total test files."""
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

    integration = tool_result.raw_output.get("integration_test_files", 0)
    ratio_percent = (integration / total) * 100
    value = _band_value(ratio_percent)
    if value < 10.0:
        target = next(bound for bound in _BAND_UPPER_BOUNDS if ratio_percent <= bound)
        add_repo_level_finding(
            session,
            scoring_run,
            criterion,
            FindingSeverity.MEDIUM if integration == 0 else FindingSeverity.LOW,
            _description(integration, total, ratio_percent, tool_result.raw_output),
            "Add integration tests exercising real components together; the next band "
            f"starts above {target:.0f}% of test files (above 50% scores 10).",
            "integration-test-ratio-below-target",
        )

    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _band_value(ratio_percent: float) -> float:
    # Bands: 0%->0, 0-10%->4, 10-25%->6, 25-50%->8, >50%->10 (spec §3.4). Resolved
    # during design but provisional -- not yet calibrated against real portfolio data
    # (spec §11), same discipline as every prior increment's thresholds.
    if ratio_percent <= 0.0:
        return 0.0
    if ratio_percent <= 10.0:
        return 4.0
    if ratio_percent <= 25.0:
        return 6.0
    if ratio_percent <= 50.0:
        return 8.0
    return 10.0


def _description(
    integration: int, total: int, ratio_percent: float, raw_output: dict[str, Any]
) -> str:
    text = (
        f"{integration} of {total} backend test files are integration tests ({ratio_percent:.0f}%)"
    )
    excluded = raw_output.get("excluded") or {}
    left_out = [
        f"{count} {label}"
        for label, count in (
            ("frontend", excluded.get("frontend", 0)),
            ("e2e/smoke", excluded.get("e2e_or_smoke", 0)),
        )
        if count
    ]
    if left_out:
        noun = "file" if sum(excluded.values()) == 1 else "files"
        text += f", {' and '.join(left_out)} {noun} left out"
    signals = Counter(f.get("signal") for f in raw_output.get("files", []) if f.get("signal"))
    if signals:
        breakdown = ", ".join(
            f"{signals[key]} {label}" for key, label in _SIGNAL_LABELS.items() if signals[key]
        )
        text += f" (by signal: {breakdown})"
    return text
