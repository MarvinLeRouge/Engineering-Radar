"""Normalizer scoring pre-commit gate coverage of lint, format and type-check hooks."""

# src/radar_audit/normalizers/precommit_gate.py
from __future__ import annotations

import re
from collections.abc import Sequence

from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import ToolResult
from radar_core.models.finding import Finding
from radar_core.models.methodology import Criterion
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session

from radar_audit.normalizers.shared import add_finding_with_recommendation, save_criterion_score

_VALIDATOR_TYPES = ("lint", "format", "type-check")

# Maps a sibling tool's tool_name to the domain its presence implies, mirroring the
# orchestrator's own python/php -> backend, javascript -> frontend mapping (spec §7).
# Used to determine which domains are actually present in the audited repo, since
# PreCommitGateRunner (scope="repo") has no direct subproject/stack info of its own.
_STACK_TOOL_NAMES: dict[str, str] = {
    "ruff-check": "backend",
    "mypy": "backend",
    "pint": "backend",
    "phpstan": "backend",
    "radon-cc": "backend",
    "phpmd-codesize": "backend",
    "eslint": "frontend",
    "tsc": "frontend",
    "eslint-complexity": "frontend",
}

# Recognized hook/command id -> (validator_type, default domain), per spec §7 points
# 1-2 (pre-commit's fixed lookup table, extended with pint/phpstan for husky's
# lint-staged chain per spec §3.1's PHP lint/type-check split). An id not present
# here contributes no matrix cell -- e.g. a custom local hook with no known tool.
_HOOK_ID_CLASSIFICATION: dict[str, tuple[str, str]] = {
    "ruff": ("lint", "backend"),
    "ruff-format": ("format", "backend"),
    "mypy": ("type-check", "backend"),
    "eslint": ("lint", "frontend"),
    "prettier": ("format", "frontend"),
    "vue-tsc": ("type-check", "frontend"),
    "tsc": ("type-check", "frontend"),
    "pint": ("lint", "backend"),
    "phpstan": ("type-check", "backend"),
}

# A package script run through a wrapper (`bash -c 'pnpm --filter web typecheck'`,
# `npm run typecheck`): the script name is the portfolio's convention for tsc/vue-tsc.
# Fallback only, after every tool keyword: a hook named "type-check" running mypy is
# a backend mypy hook, not a frontend script.
_SCRIPT_TYPE_CHECK_KEYWORDS = ("type-check", "typecheck")

# Longest keyword first, so a hook id/name/entry containing both "ruff" and
# "ruff-format" (e.g. a hook literally named "ruff-format-backend") resolves
# to the more specific "ruff-format" match instead of the shorter "ruff".
_CLASSIFICATION_KEYWORDS_BY_LENGTH = sorted(_HOOK_ID_CLASSIFICATION, key=len, reverse=True)

# Hook ids that straddle two validator types in practice and should count toward
# both cells when detected -- currently only Pint, which enforces both formatting
# and lint-like style rules in a single pass for PHP (docs/toolchain.md's
# Summit-Stats worked example flags this as an open "definitional note", resolved
# here: Pint covers both lint and format for backend, closing an otherwise
# uncoverable format/backend cell for PHP-only repos).
_STRADDLING_VALIDATOR_TYPES: dict[str, str] = {
    "pint": "format",
}


def normalize_precommit_gate(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
) -> Score | None:
    """Score pre-commit gate coverage of lint, format and type-check hooks per domain."""
    relevant = [r for r in tool_results if r.tool_name == "pre-commit-gate" and r.exit_code == 0]
    if not relevant:
        return None

    domains = _domains_present(tool_results)
    if not domains:
        return None

    tool_result = relevant[0]
    tier = tool_result.raw_output.get("tier")
    entries = tool_result.raw_output.get("entries", [])

    # HIGH by default; LOW when the lefthook.yml detection path was used
    # (spec §7 point 3 -- lefthook is unverified against any real in-scope config).
    gate_confidence = Confidence.LOW if tier == "lefthook" else Confidence.HIGH

    cells = _compute_cells(domains, entries)
    value = _gate_score_value(cells)
    _create_missing_hook_findings(
        session, scoring_run, criterion, tool_result, cells, gate_confidence
    )

    return save_criterion_score(session, scoring_run, criterion, value, gate_confidence)


def _domains_present(tool_results: list[ToolResult]) -> set[str]:
    return {
        _STACK_TOOL_NAMES[r.tool_name] for r in tool_results if r.tool_name in _STACK_TOOL_NAMES
    }


def _compute_cells(
    domains: set[str], entries: list[dict[str, str | None]]
) -> dict[tuple[str, str], bool]:
    cells: dict[tuple[str, str], bool] = {
        (validator_type, domain): False for domain in domains for validator_type in _VALIDATOR_TYPES
    }
    for entry in entries:
        for classified in _classify_entry(entry):
            if classified in cells:
                cells[classified] = True
    return cells


def _gate_score_value(cells: dict[tuple[str, str], bool]) -> float:
    applicable = len(cells)
    covered = sum(1 for is_covered in cells.values() if is_covered)
    if covered == applicable:
        return 10.0
    if covered == 0:
        return 0.0
    return (covered / applicable) * 10


def _create_missing_hook_findings(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    cells: dict[tuple[str, str], bool],
    gate_confidence: Confidence,
) -> None:
    for (validator_type, domain), is_covered in cells.items():
        if is_covered:
            continue
        description = f"No pre-commit {validator_type} hook covers {domain}"
        add_finding_with_recommendation(
            session,
            Finding(
                scoring_run_id=persisted_id(scoring_run),
                criterion_id=persisted_id(criterion),
                tool_result_id=tool_result.id,
                severity=FindingSeverity.LOW,
                description=description,
                fingerprint=compute_fingerprint(
                    criterion.stable_id, FindingSeverity.LOW, None, description
                ),
                confidence=gate_confidence,
                status=FindingStatus.OPEN,
                human_verdict=HumanVerdict.UNREVIEWED,
            ),
            f"Add a pre-commit {validator_type} hook covering {domain} to the gate config.",
        )


def _classify_entry(entry: dict[str, str | None]) -> list[tuple[str, str]]:
    hook_id = entry.get("id")
    if not isinstance(hook_id, str):
        return []
    keyword = (
        hook_id
        if hook_id in _HOOK_ID_CLASSIFICATION
        else _match_classification_keyword(hook_id, entry.get("name"), entry.get("entry"))
    )
    if keyword is None:
        return _classify_type_check_script(entry)
    validator_type, default_domain = _HOOK_ID_CLASSIFICATION[keyword]
    files = entry.get("files")
    if isinstance(files, str) and "backend" in files:
        domain = "backend"
    elif isinstance(files, str) and "frontend" in files:
        domain = "frontend"
    else:
        domain = default_domain
    classified = [(validator_type, domain)]
    extra_validator_type = _STRADDLING_VALIDATOR_TYPES.get(keyword)
    if extra_validator_type is not None:
        classified.append((extra_validator_type, domain))
    return classified


def _classify_type_check_script(entry: dict[str, str | None]) -> list[tuple[str, str]]:
    values = (entry.get("id"), entry.get("name"), entry.get("entry"))
    if _match_keyword(_SCRIPT_TYPE_CHECK_KEYWORDS, *values) is None:
        return []
    # No tool name to infer the domain from: the files glob or the command
    # (`--filter backend`, `cd backend`) decides, frontend by default.
    where = " ".join(
        v.lower() for v in (entry.get("files"), entry.get("entry")) if isinstance(v, str)
    )
    return [("type-check", "backend" if "backend" in where else "frontend")]


def _match_classification_keyword(*values: str | None) -> str | None:
    return _match_keyword(_CLASSIFICATION_KEYWORDS_BY_LENGTH, *values)


def _match_keyword(keywords: Sequence[str], *values: str | None) -> str | None:
    # A hook's real identity may live in its id (upstream-repo hooks, or a
    # local hook named after its tool), its name (local hooks only), or its
    # entry command (the one field guaranteed to name the real tool, per
    # finding #5's suggested fix) -- search all three at once rather than
    # requiring the match to land in any one specific field.
    haystack = " ".join(value.lower() for value in values if isinstance(value, str))
    for keyword in keywords:
        if re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", haystack):
            return keyword
    return None
