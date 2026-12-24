"""Normalizers of the criteria whose evidence is already scored elsewhere (ADR 0015)."""

from __future__ import annotations

from collections.abc import Callable

from radar_core.models.audit import ToolResult
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import save_na_score


def refers_to(
    scoring_criterion: str,
) -> Callable[[Session, ScoringRun, Criterion, list[ToolResult]], Score]:
    """Return a normalizer that shows the criterion as N/A, naming the one that scores it.

    An N/A criterion stays in the report but has no weight and no finding.
    """

    def normalize(
        session: Session,
        scoring_run: ScoringRun,
        criterion: Criterion,
        _tool_results: list[ToolResult],
    ) -> Score:
        reason = f"scored once, under {scoring_criterion}"
        return save_na_score(session, scoring_run, criterion, reason)

    return normalize
