"""Normalizer scoring access control on HTTP routes from the route-auth heuristic (4.6a)."""

from __future__ import annotations

from typing import Any

from radar_core.enums import Confidence, FindingSeverity
from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import (
    add_repo_level_finding,
    add_tool_finding,
    has_success_payload,
    is_dismissed,
    save_criterion_score,
    save_na_score,
    severity_score,
)

_TOOL_NAME = "route-auth-heuristic"
_READ_METHODS = frozenset({"GET", "WEBSOCKET"})
_RECOMMENDATION_TEXT = (
    "Require an authenticated (and authorized) caller on this route, or dismiss the finding "
    "as a false positive if the route is meant to be public."
)


def normalize_authn_authz_hygiene(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score routes with no visible access check; a repository that protects nothing gets one
    finding for all its routes, and is not applicable once that finding is dismissed."""
    tool_result = _route_result(tool_results)
    if tool_result is None:
        return None

    routes: list[dict[str, Any]] = tool_result.raw_output["routes"]
    if not routes:
        return save_na_score(session, scoring_run, criterion, "No HTTP route detected")

    unprotected = [route for route in routes if route["status"] == "unprotected"]
    if unprotected and not any(route["status"] == "protected" for route in routes):
        return _score_without_protection(session, scoring_run, criterion, len(unprotected))

    severities = [
        severity
        for route in unprotected
        if (severity := _add_route_finding(session, scoring_run, criterion, tool_result, route))
    ]
    return save_criterion_score(
        session,
        scoring_run,
        criterion,
        severity_score(severities, len(severities)),
        Confidence.MEDIUM,
    )


def _route_result(tool_results: list[ToolResult]) -> ToolResult | None:
    return next(
        (
            result
            for result in tool_results
            if result.tool_name == _TOOL_NAME and has_success_payload(result, "routes")
        ),
        None,
    )


def _add_route_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    route: dict[str, Any],
) -> FindingSeverity | None:
    """Add the finding of an open route; its severity, or None once dismissed."""
    severity = FindingSeverity.LOW if route["method"] in _READ_METHODS else FindingSeverity.HIGH
    finding = add_tool_finding(
        session,
        scoring_run,
        criterion,
        tool_result,
        severity=severity,
        description=f"{route['method']} {route['path']}: no visible access control",
        recommendation_text=_RECOMMENDATION_TEXT,
        confidence=Confidence.MEDIUM,
        file=route["file"],
        line=route["line"],
    )
    return None if is_dismissed(session, finding) else severity


def _score_without_protection(
    session: Session, scoring_run: ScoringRun, criterion: Criterion, route_count: int
) -> Score:
    finding = add_repo_level_finding(
        session,
        scoring_run,
        criterion,
        FindingSeverity.HIGH,
        f"No access control detected on any route ({route_count} routes that are not public)",
        "Add authentication to the application, or dismiss this finding as a false positive if "
        "it only runs locally or is meant to be fully public.",
        "no-access-control",
    )
    if is_dismissed(session, finding):
        return save_na_score(
            session, scoring_run, criterion, "No access control needed (human verdict)"
        )
    return save_criterion_score(
        session,
        scoring_run,
        criterion,
        severity_score([FindingSeverity.HIGH], 1),
        Confidence.MEDIUM,
    )
