"""Normalizer scoring built container images from Trivy vulnerability reports."""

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
    is_dismissed,
    save_criterion_score,
)

_FIXABLE_RECOMMENDATION = (
    "Rebuild the container image on a patched base image, or bump {pkg} to {fix_version}."
)
_UNFIXED_RECOMMENDATION = (
    "No upstream fix yet ({status}): track it, or move to a base image without {pkg}."
)
_SEVERITY_ENUM = {"HIGH": FindingSeverity.HIGH, "CRITICAL": FindingSeverity.CRITICAL}
# Trivy is invoked with --severity HIGH,CRITICAL (per toolchain.md), so only these
# two rows of the band table are ever reachable -- provisional pending Phase 5
# portfolio-wide calibration, per the category-4 spec's §3.1.
_BAND_VALUE = {"NONE": 10.0, "HIGH": 4.0, "CRITICAL": 2.0}
_SEVERITY_RANK = {"NONE": 0, "HIGH": 1, "CRITICAL": 2}
# Vulnerabilities nobody can patch yet still weigh on the score, but only down to this
# ceiling: the bands above are kept for what the maintainer can fix today.
_UNFIXED_ONLY_VALUE = 8.0


def normalize_container_image_vulnerabilities(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score built container images by their Trivy-reported vulnerabilities, one finding each.

    Fixable vulnerabilities set the severity band; vulnerabilities without an upstream
    fix only cap the score at 8.0.
    """
    relevant = [
        r
        for r in tool_results
        if r.tool_name == "trivy-image" and r.raw_output.get("image_found") is True
    ]
    if not relevant:
        return None

    worst, has_unfixed = _record_vulnerabilities(session, scoring_run, criterion, relevant)
    value = _BAND_VALUE[worst]
    if worst == "NONE" and has_unfixed:
        value = _UNFIXED_ONLY_VALUE
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.HIGH)


def _record_vulnerabilities(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    relevant: list[ToolResult],
) -> tuple[str, bool]:
    """Persist one finding per vulnerability; return (worst fixable severity, any unfixed left)."""
    worst = "NONE"
    has_unfixed = False
    for tool_result in relevant:
        for vuln in tool_result.raw_output.get("vulnerabilities", []):
            severity = vuln.get("severity", "HIGH")
            fix_available = bool(vuln.get("fix_version"))
            finding = _add_vulnerability_finding(
                session, scoring_run, criterion, tool_result, vuln, severity, fix_available
            )
            if is_dismissed(session, finding):
                continue
            if not fix_available:
                has_unfixed = True
            elif _SEVERITY_RANK.get(severity, 1) > _SEVERITY_RANK[worst]:
                worst = severity
    return worst, has_unfixed


def _add_vulnerability_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    vuln: dict[str, Any],
    severity: str,
    fix_available: bool,
) -> Finding:
    resolved_severity = _SEVERITY_ENUM.get(severity, FindingSeverity.HIGH)
    # The description feeds the fingerprint: fix details stay out of it, so a
    # human verdict survives the day a fix gets published.
    description = f"{vuln['id']}: {vuln['pkg']}"
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=resolved_severity,
            description=description,
            # Images built from the same base share CVEs: the subproject keeps
            # each image's findings, and their verdicts, apart.
            file=tool_result.subproject_path,
            fingerprint=compute_fingerprint(
                criterion.stable_id, resolved_severity, tool_result.subproject_path, description
            ),
            confidence=Confidence.HIGH,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
            fix_available=fix_available,
        ),
        _recommendation(vuln, fix_available),
    )


def _recommendation(vuln: dict[str, Any], fix_available: bool) -> str:
    if fix_available:
        return _FIXABLE_RECOMMENDATION.format(pkg=vuln["pkg"], fix_version=vuln["fix_version"])
    # Trivy's own status (affected, will_not_fix, fix_deferred, end_of_life...) when known.
    status = vuln.get("status") or "affected"
    return _UNFIXED_RECOMMENDATION.format(pkg=vuln["pkg"], status=status)
