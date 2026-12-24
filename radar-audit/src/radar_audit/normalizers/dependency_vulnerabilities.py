"""Normalizer scoring declared dependency vulnerabilities from audit tools."""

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
    UNFIXED_ONLY_SCORE,
    add_finding_with_recommendation,
    has_success_payload,
    is_dismissed,
    save_criterion_score,
    severity_score,
)

_RELEVANT_TOOLS = {"pip-audit", "pnpm-audit", "composer-audit"}
_UNFIXED_RECOMMENDATION_TEXT = "No fixed version yet: watch the advisory, or replace the package."
_RECOMMENDATION_TEXT = (
    "Upgrade the vulnerable dependency to a patched version, or apply the available fix."
)
_SEVERITY_ENUM = {
    "CRITICAL": FindingSeverity.CRITICAL,
    "HIGH": FindingSeverity.HIGH,
    "MEDIUM": FindingSeverity.MEDIUM,
    "LOW": FindingSeverity.LOW,
}


def normalize_dependency_vulnerabilities(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score vulnerable dependencies by worst severity and number of packages to update.

    Vulnerabilities without a fix only cap the score at 8.0.
    """
    relevant = [
        r
        for r in tool_results
        if r.tool_name in _RELEVANT_TOOLS
        and r.raw_output.get("manifest_found") is True
        # A failed audit (crash record, unparsable output, tool-reported error) is
        # missing data, never a clean "no vulnerabilities" result.
        and has_success_payload(r, "vulnerabilities")
    ]
    if not relevant:
        return None

    severities: set[FindingSeverity] = set()
    packages: set[tuple[int | None, str]] = set()
    has_unfixed = False
    for tool_result in relevant:
        for vuln in tool_result.raw_output["vulnerabilities"]:
            severity = vuln.get("severity", "MEDIUM")
            resolved_severity = _SEVERITY_ENUM.get(severity, FindingSeverity.MEDIUM)
            # Results stored before the runners reported it carry no flag: assumed fixable.
            fix_available = vuln.get("fix_available", True)
            description = f"{vuln['id']}: vulnerable dependency {vuln['package']}"
            finding = add_finding_with_recommendation(
                session,
                Finding(
                    scoring_run_id=persisted_id(scoring_run),
                    criterion_id=persisted_id(criterion),
                    tool_result_id=tool_result.id,
                    severity=resolved_severity,
                    description=description,
                    fingerprint=compute_fingerprint(
                        criterion.stable_id, resolved_severity, None, description
                    ),
                    confidence=Confidence.HIGH,
                    status=FindingStatus.OPEN,
                    human_verdict=HumanVerdict.UNREVIEWED,
                    fix_available=fix_available,
                ),
                _RECOMMENDATION_TEXT if fix_available else _UNFIXED_RECOMMENDATION_TEXT,
            )
            if is_dismissed(session, finding):
                continue
            if not fix_available:
                has_unfixed = True
                continue
            severities.add(resolved_severity)
            packages.add((tool_result.id, vuln["package"]))

    value = severity_score(severities, len(packages))
    if not packages and has_unfixed:
        value = UNFIXED_ONLY_SCORE
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.HIGH)
