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
    UNFIXED_ONLY_SCORE,
    add_finding_with_recommendation,
    has_success_payload,
    is_dismissed,
    save_criterion_score,
    severity_score,
)

_FIXABLE_RECOMMENDATION = (
    "Rebuild the container image on a patched base image, or bump {pkg} to {fix_version}."
)
_UNFIXED_RECOMMENDATION = (
    "No upstream fix yet ({status}): track it, or move to a base image without {pkg}."
)
_SEVERITY_ENUM = {"HIGH": FindingSeverity.HIGH, "CRITICAL": FindingSeverity.CRITICAL}


def normalize_container_image_vulnerabilities(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score built container images by their Trivy-reported vulnerabilities, one finding each.

    Fixable vulnerabilities set the score by worst severity and number of packages to
    update; vulnerabilities without an upstream fix only cap it at 8.0.
    """
    relevant = [
        r
        for r in tool_results
        if r.tool_name == "trivy-image"
        and r.raw_output.get("image_found") is True
        # A failed scan is missing data, never a clean "no vulnerabilities" result.
        and has_success_payload(r, "vulnerabilities")
    ]
    if not relevant:
        return None

    severities, packages, has_unfixed = _record_vulnerabilities(
        session, scoring_run, criterion, relevant
    )
    value = severity_score(severities, len(packages))
    if not packages and has_unfixed:
        value = UNFIXED_ONLY_SCORE
    return save_criterion_score(session, scoring_run, criterion, value, Confidence.HIGH)


def _record_vulnerabilities(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    relevant: list[ToolResult],
) -> tuple[set[FindingSeverity], set[tuple[int | None, str]], bool]:
    """Persist one finding per vulnerability.

    Returns the severities and the (image result, package) pairs of the fixable ones, and
    whether any vulnerability without a fix is left.
    """
    severities: set[FindingSeverity] = set()
    packages: set[tuple[int | None, str]] = set()
    has_unfixed = False
    for tool_result in relevant:
        for vuln in tool_result.raw_output["vulnerabilities"]:
            severity = vuln.get("severity", "HIGH")
            fix_available = bool(vuln.get("fix_version"))
            finding = _add_vulnerability_finding(
                session, scoring_run, criterion, tool_result, vuln, severity, fix_available
            )
            if is_dismissed(session, finding):
                continue
            if not fix_available:
                has_unfixed = True
                continue
            severities.add(FindingSeverity(finding.severity))
            packages.add((tool_result.id, vuln["pkg"]))
    return severities, packages, has_unfixed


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
