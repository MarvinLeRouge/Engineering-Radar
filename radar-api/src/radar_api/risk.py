"""Weighted risk of a scoring run, shared by the score history and the report."""

from __future__ import annotations

from dataclasses import dataclass

from radar_core.enums import SEVERITY_RISK_WEIGHT, FindingSeverity, FindingStatus, HumanVerdict
from radar_core.models.finding import Finding
from radar_core.models.scoring import ScoringRun
from sqlalchemy import func
from sqlmodel import Session, col, select

from radar_api.schemas.history import SeverityRiskPoint

_RISK_SEVERITIES = [s for s in FindingSeverity if SEVERITY_RISK_WEIGHT[s] > 0]


@dataclass(frozen=True)
class RiskSummary:
    """Weighted risk of one scoring run, per severity and in total.

    `actionable_risk_index` leaves out findings with no fix available today; it is None
    as soon as any finding of the run carries no value (runs scored before fix tracking).
    """

    points: list[SeverityRiskPoint]
    risk_index: int
    actionable_risk_index: int | None


def compute_risk(session: Session, scoring_run: ScoringRun) -> RiskSummary:
    """Weighted risk per severity of one scoring run: OPEN, non-FALSE_POSITIVE findings count."""
    rows = session.exec(
        select(Finding.severity, Finding.status, Finding.human_verdict, func.count())
        .where(Finding.scoring_run_id == scoring_run.id)
        .group_by(Finding.severity, Finding.status, Finding.human_verdict)
    ).all()
    counted: dict[FindingSeverity, int] = {}
    excluded: dict[FindingSeverity, int] = {}
    wont_fix: dict[FindingSeverity, int] = {}
    for severity, status, verdict, total in rows:
        is_counted = status == FindingStatus.OPEN and verdict != HumanVerdict.FALSE_POSITIVE
        target = counted if is_counted else excluded
        key = FindingSeverity(severity)
        target[key] = target.get(key, 0) + total
        if status == FindingStatus.WONT_FIX and verdict != HumanVerdict.FALSE_POSITIVE:
            wont_fix[key] = wont_fix.get(key, 0) + total
    blocked = _blocked_by_severity(session, scoring_run)
    fix_status_known = not session.exec(
        select(func.count())
        .where(Finding.scoring_run_id == scoring_run.id)
        .where(col(Finding.fix_available).is_(None))
    ).one()

    points = [
        SeverityRiskPoint(
            severity=severity.value,
            weight=SEVERITY_RISK_WEIGHT[severity],
            count=counted.get(severity, 0),
            excluded=excluded.get(severity, 0),
            wont_fix=wont_fix.get(severity, 0),
            blocked=blocked.get(severity, 0),
            weighted=counted.get(severity, 0) * SEVERITY_RISK_WEIGHT[severity],
        )
        for severity in _RISK_SEVERITIES
    ]
    risk_index = sum(point.weighted for point in points)
    actionable = risk_index - sum(point.blocked * point.weight for point in points)
    return RiskSummary(points, risk_index, actionable if fix_status_known else None)


def _blocked_by_severity(session: Session, scoring_run: ScoringRun) -> dict[FindingSeverity, int]:
    """Counted findings (OPEN, not FALSE_POSITIVE) with no fix available today, per severity."""
    rows = session.exec(
        select(Finding.severity, func.count())
        .where(Finding.scoring_run_id == scoring_run.id)
        .where(Finding.status == FindingStatus.OPEN)
        .where(Finding.human_verdict != HumanVerdict.FALSE_POSITIVE)
        .where(col(Finding.fix_available).is_(False))
        .group_by(Finding.severity)
    ).all()
    return {FindingSeverity(severity): total for severity, total in rows}
