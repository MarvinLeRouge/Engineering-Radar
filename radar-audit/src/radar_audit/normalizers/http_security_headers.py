"""Normalizer scoring HTTP security headers from the MDN HTTP Observatory scan (4.6b)."""

from __future__ import annotations

from typing import Any

from radar_core.enums import Confidence, FindingSeverity
from radar_core.live_measurement import HTTP_OBSERVATORY
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.deployment import deployed_host
from radar_audit.normalizers.shared import (
    add_tool_finding,
    get_repository_path,
    has_success_payload,
    is_dismissed,
    save_criterion_score,
    save_na_score,
)

_HIGH_PENALTY = 40
_MEDIUM_PENALTY = 20
_NO_ADDRESS_NA_REASON = "No deployed address found in a production compose file"
_RECOMMENDATION_TEXT = (
    "Fix this on the server that answers in production, then deploy. Each test is explained at "
    "https://developer.mozilla.org/en-US/observatory/docs/tests_and_scoring"
)


def normalize_http_security_headers(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score 100 minus the scan's penalties, its bonuses left out; None if nothing was measured."""
    tool_result = next(
        (
            result
            for result in tool_results
            if result.tool_name == HTTP_OBSERVATORY and has_success_payload(result, "tests")
        ),
        None,
    )
    if tool_result is None:
        if deployed_host(get_repository_path(session, scoring_run)) is None:
            return save_na_score(session, scoring_run, criterion, _NO_ADDRESS_NA_REASON)
        return None

    penalty = sum(
        _counted_penalty(session, scoring_run, criterion, tool_result, test)
        for test in tool_result.raw_output["tests"]
        if test["score_modifier"] < 0
    )
    return save_criterion_score(
        session, scoring_run, criterion, max(0, 100 - penalty) / 10, Confidence.MEDIUM
    )


def _counted_penalty(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    test: dict[str, Any],
) -> int:
    """Add the finding of a failed test; the points it costs, 0 once dismissed."""
    points: int = -test["score_modifier"]
    finding = add_tool_finding(
        session,
        scoring_run,
        criterion,
        tool_result,
        severity=_severity(points),
        description=f"{test['name']}: {test['result']} (-{points} points)",
        recommendation_text=_RECOMMENDATION_TEXT,
        confidence=Confidence.MEDIUM,
    )
    return 0 if is_dismissed(session, finding) else points


def _severity(points: int) -> FindingSeverity:
    if points >= _HIGH_PENALTY:
        return FindingSeverity.HIGH
    return FindingSeverity.MEDIUM if points >= _MEDIUM_PENALTY else FindingSeverity.LOW
