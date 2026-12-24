"""Normalizer scoring whether CI workflows execute a test command."""

from __future__ import annotations

from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import add_finding_with_recommendation, save_criterion_score

_RECOMMENDATION_TEXT = "Add a CI workflow step that runs the test suite on every push."


def normalize_ci_test_execution(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score whether any CI workflow invokes a test command, from the ci-workflow scan."""
    relevant = [r for r in tool_results if r.tool_name == "ci-workflow" and r.exit_code == 0]
    if not relevant:
        return None

    tool_result = relevant[0]
    test_execution_found = bool(tool_result.raw_output.get("test_execution_found", False))

    if not test_execution_found:
        # Total absence of CI test execution is always a real gap (never N/A) --
        # unlike 3.3, nothing structurally prevents any repo from having CI.
        add_finding_with_recommendation(
            session,
            Finding(
                scoring_run_id=persisted_id(scoring_run),
                criterion_id=persisted_id(criterion),
                tool_result_id=tool_result.id,
                severity=FindingSeverity.MEDIUM,
                description="No CI workflow invokes any test command",
                fingerprint=compute_fingerprint(
                    criterion.stable_id,
                    FindingSeverity.MEDIUM,
                    None,
                    "No CI workflow invokes any test command",
                ),
                confidence=Confidence.HIGH,
                status=FindingStatus.OPEN,
                human_verdict=HumanVerdict.UNREVIEWED,
            ),
            _RECOMMENDATION_TEXT,
        )

    return save_criterion_score(
        session, scoring_run, criterion, 10.0 if test_execution_found else 0.0, Confidence.HIGH
    )
