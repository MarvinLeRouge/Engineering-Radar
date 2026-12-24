"""Normalizer scoring Traefik routing parity between local and production compose files."""

# radar-audit/src/radar_audit/normalizers/traefik_parity.py
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict, ScoreLevel
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import (
    add_finding_with_recommendation,
    find_prod_compose,
    get_repository_path,
    is_dismissed,
    save_criterion_score,
)

_LOCAL_COMPOSE_FILENAME = "docker-compose.yml"
_NO_PROD_FILE_NA_REASON = "No production compose file found (no long-lived service to proxy)"
_NO_TRAEFIK_NA_REASON = "No Traefik-routed services found in either compose file"
_ALL_DISMISSED_NA_REASON = (
    "Every Traefik-routed service is meant for one environment only (findings dismissed)"
)


def normalize_traefik_parity(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score Traefik router parity between local and prod compose files, or N/A if none routed."""
    target_path = get_repository_path(session, scoring_run)

    local_services = _traefik_services(target_path / _LOCAL_COMPOSE_FILENAME)
    if local_services is None:
        return None

    prod_path = find_prod_compose(target_path)
    if prod_path is None:
        return _na_score(session, scoring_run, criterion, _NO_PROD_FILE_NA_REASON)

    prod_services = _traefik_services(prod_path)
    if prod_services is None:
        return _na_score(session, scoring_run, criterion, _NO_PROD_FILE_NA_REASON)

    both = local_services & prod_services
    union = local_services | prod_services
    if not union:
        return _na_score(session, scoring_run, criterion, _NO_TRAEFIK_NA_REASON)

    counted = union - _dismissed_services(
        session, scoring_run, criterion, union - both, local_services
    )
    if not counted:
        return _na_score(session, scoring_run, criterion, _ALL_DISMISSED_NA_REASON)
    return save_criterion_score(
        session, scoring_run, criterion, (len(both) / len(counted)) * 10, Confidence.HIGH
    )


def _dismissed_services(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    one_sided: set[str],
    local_services: set[str],
) -> set[str]:
    """Add one finding per service routed on one side only; return those marked FALSE_POSITIVE
    (a service meant for one environment, such as a local-only tool)."""
    dismissed = set()
    for service in sorted(one_sided):
        missing_side = "prod" if service in local_services else "local"
        description = f"Service '{service}' is Traefik-routed but missing a {missing_side} router"
        finding = add_finding_with_recommendation(
            session,
            Finding(
                scoring_run_id=persisted_id(scoring_run),
                criterion_id=persisted_id(criterion),
                severity=FindingSeverity.LOW,
                description=description,
                fingerprint=compute_fingerprint(
                    criterion.stable_id, FindingSeverity.LOW, None, description
                ),
                confidence=Confidence.HIGH,
                status=FindingStatus.OPEN,
                human_verdict=HumanVerdict.UNREVIEWED,
            ),
            f"Add matching Traefik labels for '{service}' to the {missing_side} compose file.",
        )
        if is_dismissed(session, finding):
            dismissed.add(service)
    return dismissed


def _na_score(
    session: Session, scoring_run: ScoringRun, criterion: Criterion, reason: str
) -> Score:
    score = Score(
        scoring_run_id=persisted_id(scoring_run),
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=0.0,
        confidence=Confidence.HIGH,
        na_reason=reason,
    )
    session.add(score)
    session.commit()
    session.refresh(score)
    return score


def _traefik_services(compose_path: Path) -> set[str] | None:
    if not compose_path.is_file():
        return None
    try:
        data = yaml.safe_load(compose_path.read_text())
    except yaml.YAMLError:
        return None
    if not isinstance(data, dict):
        return None
    services = data.get("services")
    if not isinstance(services, dict):
        return set()

    return {
        name
        for name, definition in services.items()
        if isinstance(definition, dict) and _service_has_traefik_enabled(definition)
    }


def _service_has_traefik_enabled(definition: dict[str, Any]) -> bool:
    labels = definition.get("labels") or []
    if isinstance(labels, dict):
        enabled = labels.get("traefik.enable")
        if isinstance(enabled, bool):
            return enabled
        return str(enabled).strip().strip('"').strip("'").lower() == "true"
    return any(
        str(label).strip().strip('"').strip("'") == "traefik.enable=true" for label in labels
    )
