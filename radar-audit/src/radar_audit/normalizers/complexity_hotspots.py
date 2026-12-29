"""Normalizer scoring complexity hotspots: complex functions in files that change often."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.cyclomatic_complexity import _extract_blocks, _has_usable_payload
from radar_audit.normalizers.shared import (
    add_finding_with_recommendation,
    band_value,
    is_dismissed,
    save_criterion_score,
    worst_of,
)

_USABLE_EXIT_CODES_BY_TOOL = {
    "radon-cc": {0},
    "eslint-complexity": {0, 1},
    "phpmd-codesize": {0, 2},
}
_OUTLIER_COMPLEXITY_THRESHOLD = 10
# Set from portfolio data (ADR 0015): about one commit a month over the churn window.
_MIN_COMMITS = 5
_BANDS: tuple[tuple[int, float], ...] = ((0, 10.0), (2, 8.0), (5, 6.0), (10, 4.0))
_ABOVE_HIGHEST_BAND_VALUE = 2.0
_RECOMMENDATION_TEXT = (
    "This function is complex and its file changes often: refactor it before "
    "complex functions in files that rarely change."
)


def normalize_complexity_hotspots(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score complexity hotspots by counting complex functions in files that change often.

    Without a usable git history the criterion stays unscored: 10 would be misleading.
    """
    relevant = [
        r
        for r in tool_results
        if r.exit_code in _USABLE_EXIT_CODES_BY_TOOL.get(r.tool_name, set())
        and _has_usable_payload(r)
    ]
    churn = next((r for r in tool_results if r.tool_name == "git-churn" and r.exit_code == 0), None)
    if not relevant or churn is None:
        return None

    worst = worst_of(
        _score_tool_result(session, scoring_run, criterion, r, churn.raw_output) for r in relevant
    )
    if worst is None:
        return None
    return save_criterion_score(session, scoring_run, criterion, *worst)


def _score_tool_result(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    churn: dict[str, Any],
) -> tuple[float, Confidence]:
    tool_confidence = _confidence_for_tool(tool_result.tool_name)
    counted = 0
    for block in _extract_blocks(tool_result):
        if int(block["complexity"]) <= _OUTLIER_COMPLEXITY_THRESHOLD:
            continue
        # Complexity tools report paths from the sub-project, git from the repository root.
        path = PurePosixPath(tool_result.subproject_path) / (block.get("file") or "")
        commits = churn["commits_per_file"].get(str(path), 0)
        if commits < _MIN_COMMITS:
            continue
        description = (
            f"{block.get('name') or 'function'} has cyclomatic complexity {block['complexity']} "
            f"and its file changed in {commits} commits over {churn['window_days']} days"
        )
        finding = _add_hotspot_finding(
            session, scoring_run, criterion, tool_result, block, description, tool_confidence
        )
        if not is_dismissed(session, finding):
            counted += 1
    return band_value(counted, _BANDS, _ABOVE_HIGHEST_BAND_VALUE), tool_confidence


def _add_hotspot_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    block: dict[str, Any],
    description: str,
    tool_confidence: Confidence,
) -> Finding:
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=FindingSeverity.MEDIUM,
            description=description,
            file=block.get("file"),
            line=block.get("line"),
            magnitude=float(block["complexity"]),
            # Same label convention as 2.3's finding for the same block
            # (qualified name, not the volatile complexity or commit count), but a
            # different criterion -- so this fingerprint is distinct
            # from 2.3's for the exact same function, by design.
            fingerprint=compute_fingerprint(
                criterion.stable_id,
                FindingSeverity.MEDIUM,
                block.get("file"),
                block.get("name") or "function",
            ),
            confidence=tool_confidence,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        _RECOMMENDATION_TEXT,
    )


def _confidence_for_tool(tool_name: str) -> Confidence:
    return Confidence.HIGH if tool_name == "radon-cc" else Confidence.MEDIUM
