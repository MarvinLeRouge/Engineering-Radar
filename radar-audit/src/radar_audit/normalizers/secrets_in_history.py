"""Normalizer scoring secrets in git history from gitleaks findings."""

from __future__ import annotations

import re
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
    HIGHEST_SCORE_BY_SEVERITY,
    add_finding_with_recommendation,
    graduated_score,
    has_success_payload,
    is_dismissed,
    save_criterion_score,
)

_RECOMMENDATION_TEXT = (
    "Rotate the exposed secret and purge it from git history, then move it to a secret manager."
)

# Pre-filter rules per quality-framework.md§3.2 (Phase 3 pilot calibration): a
# generic-api-key hit in a tests?/ path on a fake_*/mock_*/dummy_* variable, or a
# hit whose file matches .env.*.example/.template/.sample, is a probable false
# positive -- held at low confidence rather than counted as "confirmed" (the P1
# critical penalty itself is out of scope for this increment, see the spec).
_TEST_PATH_RE = re.compile(r"(^|/)tests?(/|$)")
_TEST_VAR_RE = re.compile(r"\b(fake|mock|dummy)_\w*", re.IGNORECASE)
_ENV_EXAMPLE_RE = re.compile(r"\.env\.[^/]*\.(example|template|sample)$")


def _is_pre_filtered(finding: dict[str, Any]) -> bool:
    if finding["rule"] == "generic-api-key":
        if _TEST_PATH_RE.search(finding["file"]) and _TEST_VAR_RE.search(finding["match"]):
            return True
    return bool(_ENV_EXAMPLE_RE.search(finding["file"]))


def _add_secret_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    finding: dict[str, Any],
) -> Finding:
    """Add the finding, with a LOW confidence when it is pre-filtered."""
    pre_filtered = _is_pre_filtered(finding)
    # "match" is the actual matched secret text -- the only field that
    # distinguishes two findings for the same rule in the same file
    # (gitleaks' "match"/"secret" fields, unlike line numbers, are
    # stable across unrelated edits elsewhere in the file).
    label = f"{finding['rule']}: {finding['match']}"
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=FindingSeverity.HIGH,
            description=f"{finding['rule']}: potential secret in {finding['file']}",
            file=finding["file"],
            line=finding["line"],
            fingerprint=compute_fingerprint(
                criterion.stable_id, FindingSeverity.HIGH, finding["file"], label
            ),
            confidence=Confidence.LOW if pre_filtered else Confidence.HIGH,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        _RECOMMENDATION_TEXT,
    )


def _score_value(confirmed: int, any_pre_filtered: bool) -> float:
    if confirmed:
        return graduated_score(HIGHEST_SCORE_BY_SEVERITY[FindingSeverity.CRITICAL], confirmed)
    if any_pre_filtered:
        return 8.0
    return 10.0


def normalize_secrets_in_history(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score git history secrets from gitleaks findings, split into confirmed and pre-filtered."""
    # A failed gitleaks run (crash record, Docker unreachable, missing report) is
    # missing data, never a clean "no secrets" result.
    relevant = [
        r for r in tool_results if r.tool_name == "gitleaks" and has_success_payload(r, "findings")
    ]
    if not relevant:
        return None

    # One secret found in several commits is one secret to revoke: same fingerprint.
    confirmed: set[str | None] = set()
    any_pre_filtered = False
    for tool_result in relevant:
        for finding in tool_result.raw_output["findings"]:
            added = _add_secret_finding(session, scoring_run, criterion, tool_result, finding)
            if is_dismissed(session, added):
                continue
            if added.confidence == Confidence.LOW:
                any_pre_filtered = True
            else:
                confirmed.add(added.fingerprint)

    value = _score_value(len(confirmed), any_pre_filtered)

    return save_criterion_score(session, scoring_run, criterion, value, Confidence.HIGH)
