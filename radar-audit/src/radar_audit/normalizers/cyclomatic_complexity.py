"""Normalizer scoring cyclomatic complexity from the worst function complexity."""

from __future__ import annotations

from typing import Any

from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import (
    add_finding_with_recommendation,
    band_value,
    graduated_score,
    is_dismissed,
    save_criterion_score,
    worst_of,
)

# Each tool's own convention for "ran successfully and produced usable
# data" differs (confirmed against a real portfolio repo in Task 17):
# radon-cc always exits 0; eslint-complexity is configured with
# `complexity: ["error", 0]` so it exits 1 on virtually every real file
# with a function; phpmd's codesize ruleset exits 2 (not 1) when it finds
# violations, reserving 0 for a clean scan.
_USABLE_EXIT_CODES_BY_TOOL = {
    "radon-cc": {0},
    "eslint-complexity": {0, 1},
    "phpmd-codesize": {0, 2},
}
_RELEVANT_TOOLS = set(_USABLE_EXIT_CODES_BY_TOOL)
# Highest score by worst complexity (ADR 0015); the number of functions above 10 lowers it.
_BANDS: tuple[tuple[int, float], ...] = ((10, 10.0), (20, 8.0), (30, 6.0), (40, 4.0))
_ABOVE_HIGHEST_BAND_VALUE = 2.0
_WORST_COMPLEXITY_THRESHOLD_FOR_FINDING = 10
_RECOMMENDATION_TEXT = (
    "Break this function into smaller, single-purpose pieces to reduce its cyclomatic complexity."
)


def normalize_cyclomatic_complexity(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score cyclomatic complexity by the worst function and the number of functions above 10."""
    relevant = usable_complexity_results(tool_results)
    if not relevant:
        return None

    worst = worst_of(_score_tool_result(session, scoring_run, criterion, r) for r in relevant)
    if worst is None:
        return None
    return save_criterion_score(session, scoring_run, criterion, *worst)


def _score_tool_result(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
) -> tuple[float, Confidence] | None:
    blocks = _extract_blocks(tool_result)
    if not blocks:
        return None
    tool_confidence = _confidence_for_tool(tool_result.tool_name)
    counted: list[int] = []
    for block in blocks:
        complexity = int(block["complexity"])
        if complexity > _WORST_COMPLEXITY_THRESHOLD_FOR_FINDING:
            finding = _add_complexity_finding(
                session, scoring_run, criterion, tool_result, block, tool_confidence
            )
            if not is_dismissed(session, finding):
                counted.append(complexity)
    highest = band_value(max(counted, default=0), _BANDS, _ABOVE_HIGHEST_BAND_VALUE)
    return graduated_score(highest, len(counted)), tool_confidence


def _add_complexity_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    block: dict[str, Any],
    tool_confidence: Confidence,
) -> Finding:
    severity = FindingSeverity.MEDIUM
    description = f"{block.get('name', 'function')} has cyclomatic complexity {block['complexity']}"
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=severity,
            description=description,
            file=block.get("file"),
            line=block.get("line"),
            magnitude=float(block["complexity"]),
            # The complexity score itself is deliberately excluded from the
            # label: it's the volatile part that churns on every edit, while
            # the qualified block name is stable.
            fingerprint=compute_fingerprint(
                criterion.stable_id, severity, block.get("file"), block.get("name") or "function"
            ),
            confidence=tool_confidence,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        _RECOMMENDATION_TEXT,
    )


def _confidence_for_tool(tool_name: str) -> Confidence:
    # radon is validated (spec §9); the JS/PHP candidates stay MEDIUM until
    # smoke-tested against a real repo (Task 17).
    return Confidence.HIGH if tool_name == "radon-cc" else Confidence.MEDIUM


def usable_complexity_results(tool_results: list[ToolResult]) -> list[ToolResult]:
    """Keep the complexity tool results that hold real data (shared by criteria 2.3 and 5.1)."""
    return [
        r
        for r in tool_results
        if r.exit_code in _USABLE_EXIT_CODES_BY_TOOL.get(r.tool_name, set())
        and _has_usable_payload(r)
    ]


def _has_usable_payload(tool_result: ToolResult) -> bool:
    """Tell a real tool payload apart from a runner's fallback payload.

    A payload with its data key present but empty is a real, clean run. A
    fallback payload (unparsable output, e.g. an npx fetch failure) carries
    raw stdout instead, and must count as no data rather than as zero blocks.
    """
    raw_output = tool_result.raw_output
    if tool_result.tool_name == "radon-cc":
        return not {"stdout", "stderr"} <= raw_output.keys()
    if tool_result.tool_name == "eslint-complexity":
        return "complexities" in raw_output
    return "violations" in raw_output and "stdout" not in raw_output


def _extract_blocks(tool_result: ToolResult) -> list[dict[str, Any]]:
    if tool_result.tool_name == "radon-cc":
        blocks = []
        for file_path, entries in tool_result.raw_output.items():
            for entry in entries:
                # radon qualifies methods with their own "classname" field,
                # unused until now -- without it, two same-named methods on
                # different classes in the same file would collide.
                classname = entry.get("classname")
                qualified_name = f"{classname}.{entry['name']}" if classname else entry["name"]
                blocks.append(
                    {
                        "complexity": entry["complexity"],
                        "name": qualified_name,
                        "file": file_path,
                        "line": entry.get("lineno"),
                    }
                )
        return blocks
    if tool_result.tool_name == "eslint-complexity":
        return [
            {
                "complexity": c["complexity"],
                "name": c.get("name"),
                "file": c["file"],
                "line": c["line"],
            }
            for c in tool_result.raw_output.get("complexities", [])
        ]
    return [
        {
            "complexity": v["complexity"],
            "name": _phpmd_qualified_name(v),
            "file": v["file"],
            "line": v["line"],
        }
        for v in tool_result.raw_output.get("violations", [])
        if v.get("ruleset") == "codesize"
    ]


def _phpmd_qualified_name(violation: dict[str, Any]) -> str | None:
    class_name = violation.get("class")
    method_name = violation.get("method")
    if class_name and method_name:
        return f"{class_name}.{method_name}"
    return class_name or method_name
