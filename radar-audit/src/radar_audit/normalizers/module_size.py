"""Normalizer scoring module size from per-file non-blank line counts."""

from __future__ import annotations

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
    is_dismissed,
    save_criterion_score,
)

_RELEVANT_TOOLS = {"radon-raw", "static-loc-count"}
# Provisional threshold, not yet calibrated against the real portfolio (see spec §7/§9).
_COVERED_LOC_THRESHOLD = 400


def normalize_module_size(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score module size by the share of source files under the non-blank line threshold."""
    relevant = [r for r in tool_results if r.tool_name in _RELEVANT_TOOLS and r.exit_code == 0]
    if not relevant:
        return None

    covered = 0
    applicable = 0
    for tool_result in relevant:
        for file_path, loc in _per_file_loc(tool_result).items():
            applicable += 1
            if loc <= _COVERED_LOC_THRESHOLD:
                covered += 1
            else:
                severity = FindingSeverity.LOW
                finding = add_finding_with_recommendation(
                    session,
                    Finding(
                        scoring_run_id=persisted_id(scoring_run),
                        criterion_id=persisted_id(criterion),
                        tool_result_id=tool_result.id,
                        severity=severity,
                        description=(
                            f"{file_path} is {loc} non-blank lines, over the "
                            f"{_COVERED_LOC_THRESHOLD}-line threshold"
                        ),
                        file=file_path,
                        magnitude=float(loc),
                        # Label is a constant: at most one finding per file for
                        # this criterion, and the LOC count (already in the
                        # displayed description) fluctuates on nearly every edit.
                        fingerprint=compute_fingerprint(
                            criterion.stable_id, severity, file_path, "module-size-exceeded"
                        ),
                        confidence=Confidence.MEDIUM,
                        status=FindingStatus.OPEN,
                        human_verdict=HumanVerdict.UNREVIEWED,
                    ),
                    f"Split {file_path} into smaller, more focused modules.",
                )
                if is_dismissed(session, finding):
                    covered += 1

    if applicable == 0:
        return None

    return save_criterion_score(
        session, scoring_run, criterion, (covered / applicable) * 10, Confidence.MEDIUM
    )


def _per_file_loc(tool_result: ToolResult) -> dict[str, int]:
    if tool_result.tool_name == "radon-raw":
        return {
            path: data["sloc"]
            for path, data in tool_result.raw_output.items()
            if isinstance(data, dict) and "sloc" in data
        }
    return dict(tool_result.raw_output.get("files", {}))
