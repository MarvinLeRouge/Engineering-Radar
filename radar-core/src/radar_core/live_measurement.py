"""Where and when a criterion scored on a deployed application was measured (ADR 0016)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlmodel import Session, col, select

from radar_core.models.audit import ToolResult

HTTP_OBSERVATORY = "mdn-http-observatory"
# Criteria scored from a live site, with the tool that measures it.
_LIVE_TOOLS = {"HTTP security headers": HTTP_OBSERVATORY}


@dataclass(frozen=True)
class LiveMeasurement:
    """The deployed host a criterion was measured on, and when."""

    host: str
    measured_at: datetime


def get_live_measurement(
    session: Session, audit_id: int, criterion_name: str
) -> LiveMeasurement | None:
    """The audit's live measurement behind a criterion, None if it has none."""
    tool_name = _LIVE_TOOLS.get(criterion_name)
    if tool_name is None:
        return None
    result = session.exec(
        select(ToolResult)
        .where(ToolResult.audit_id == audit_id, ToolResult.tool_name == tool_name)
        .order_by(col(ToolResult.id).desc())
    ).first()
    if result is None or "error" in result.raw_output or not result.raw_output.get("host"):
        return None
    return LiveMeasurement(host=result.raw_output["host"], measured_at=result.ran_at)
