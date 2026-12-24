"""Normalizer scoring static analysis findings from semgrep results."""

from __future__ import annotations

from pathlib import Path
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
    get_repository_path,
    has_success_payload,
    is_dismissed,
    npm_dependency_names,
    save_criterion_score,
)

_RECOMMENDATION_TEXT = (
    "Fix the flagged code pattern, or add a justified suppression if it is a false positive."
)
_RAW_SEVERITY_MAP = {"ERROR": "HIGH", "WARNING": "MEDIUM", "INFO": "LOW"}
_SEVERITY_ENUM = {
    "HIGH": FindingSeverity.HIGH,
    "MEDIUM": FindingSeverity.MEDIUM,
    "LOW": FindingSeverity.LOW,
}
# Worst-severity-present bands per the category-4 spec's §3.1 -- resolved but
# provisional, pending Phase 5 portfolio-wide calibration. Semgrep's default/auto
# config has no native CRITICAL tier, so that row is never actually reached here.
_BAND_VALUE = {"NONE": 10.0, "LOW": 6.0, "MEDIUM": 6.0, "HIGH": 4.0, "CRITICAL": 2.0}
_SEVERITY_RANK = {"NONE": 0, "LOW": 1, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
# `--config auto` runs Express rules on any JS file: `reply.send(...)` in a Fastify app
# reads as Express's `res.send`. They only apply where the code depends on express.
_EXPRESS_RULE_PREFIX = "javascript.express."


def normalize_sast_findings(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score static analysis findings from semgrep results, banded by worst severity present."""
    # A failed semgrep run (crash record, unparsable output, hard scan error) is
    # missing data, never a clean "no findings" result.
    relevant = [
        r for r in tool_results if r.tool_name == "semgrep" and has_success_payload(r, "results")
    ]
    if not relevant:
        return None

    repo_path = get_repository_path(session, scoring_run)
    worst = "NONE"
    for tool_result in relevant:
        for result in tool_result.raw_output["results"]:
            if _is_inapplicable_express_rule(repo_path, result):
                continue
            severity = _RAW_SEVERITY_MAP.get(result["extra"]["severity"], "MEDIUM")
            finding = _add_semgrep_finding(
                session, scoring_run, criterion, tool_result, result, severity
            )
            if is_dismissed(session, finding):
                continue
            if _SEVERITY_RANK.get(severity, 1) > _SEVERITY_RANK[worst]:
                worst = severity

    return save_criterion_score(
        session, scoring_run, criterion, _BAND_VALUE[worst], Confidence.HIGH
    )


def _add_semgrep_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    result: dict[str, Any],
    severity: str,
) -> Finding:
    resolved_severity = _SEVERITY_ENUM.get(severity, FindingSeverity.MEDIUM)
    file = result["path"]
    # Semgrep's own "fingerprint" is purpose-built to survive code
    # motion and uniquely identify a finding instance -- unlike
    # check_id+message, which repeat verbatim if the same rule fires
    # twice in one file.
    semgrep_fingerprint = result["extra"].get("fingerprint", "")
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=resolved_severity,
            description=f"{result['check_id']}: {result['extra']['message']}",
            file=file,
            line=result["start"]["line"],
            fingerprint=compute_fingerprint(
                criterion.stable_id, resolved_severity, file, semgrep_fingerprint
            ),
            confidence=Confidence.HIGH,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        _RECOMMENDATION_TEXT,
    )


def _is_inapplicable_express_rule(repo_path: Path, result: dict[str, Any]) -> bool:
    return result["check_id"].startswith(_EXPRESS_RULE_PREFIX) and not _uses_express(
        repo_path, result["path"]
    )


def _uses_express(repo_path: Path, file: str) -> bool:
    """Whether the package.json nearest to `file` (within the repository) declares express."""
    directory = (repo_path / file).parent
    while directory != repo_path and not (directory / "package.json").is_file():
        if repo_path not in directory.parents:
            return True  # outside the repository: keep the finding rather than guess
        directory = directory.parent
    return "express" in npm_dependency_names([directory])
