"""Helpers shared by normalizers: scoring-run lookup, finding creation and dependency readers."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable, Collection, Iterable, Iterator
from operator import itemgetter
from pathlib import Path

from radar_core.db import persisted_id
from radar_core.enums import Confidence, FindingSeverity, FindingStatus, HumanVerdict, ScoreLevel
from radar_core.finding_fingerprint import compute_fingerprint
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.finding import Finding, Recommendation
from radar_core.models.methodology import Category, Criterion, MethodologyVersion
from radar_core.models.repository import Repository
from radar_core.models.scoring import Score, ScoringRun
from sqlmodel import Session, select


def get_or_create_scoring_run(
    session: Session, audit: Audit, methodology_version: MethodologyVersion
) -> ScoringRun:
    """Get or create the ScoringRun for this Audit + MethodologyVersion pair.

    Mirrors orchestrator.get_or_create_audit's reuse pattern, keyed on the model's
    (audit_id, methodology_version_id) unique constraint.
    """
    existing = session.exec(
        select(ScoringRun).where(
            ScoringRun.audit_id == audit.id,
            ScoringRun.methodology_version_id == methodology_version.id,
        )
    ).first()
    if existing is not None:
        return existing

    scoring_run = ScoringRun(
        audit_id=persisted_id(audit), methodology_version_id=persisted_id(methodology_version)
    )
    session.add(scoring_run)
    session.commit()
    session.refresh(scoring_run)
    return scoring_run


class CriterionNotFoundError(ValueError):
    """Raised when a (category_name, criterion_name) pair isn't found in the seeded taxonomy."""


def get_criterion(
    session: Session,
    methodology_version_id: int,
    category_name: str,
    criterion_name: str,
) -> Criterion:
    """Look up a seeded Criterion by its category and criterion name, exactly as seeded from
    the taxonomy YAML file.
    """
    criterion = session.exec(
        select(Criterion)
        .join(Category, Category.id == Criterion.category_id)  # type: ignore[arg-type]
        .where(
            Category.methodology_version_id == methodology_version_id,
            Category.name == category_name,
            Criterion.name == criterion_name,
        )
    ).first()
    if criterion is None:
        raise CriterionNotFoundError(
            f"No criterion {criterion_name!r} in category {category_name!r} "
            f"for methodology_version_id={methodology_version_id}"
        )
    return criterion


# exit_code the orchestrator assigns to its crash-isolation record (see
# orchestrator._run_tool_safely).
CRASHED_EXIT_CODE = -1

# Criterion 1.2. Provisional threshold, not yet calibrated against the real portfolio.
DESIGN_DOC_NON_TRIVIAL_LINE_THRESHOLD = 30


_DISMISSED_FINGERPRINTS_KEY = "radar_dismissed_fingerprints"


def set_dismissed_fingerprints(session: Session, fingerprints: set[str]) -> None:
    """Record the fingerprints a human marked FALSE_POSITIVE, read by `is_dismissed`."""
    session.info[_DISMISSED_FINGERPRINTS_KEY] = frozenset(fingerprints)


def is_dismissed(session: Session, finding: Finding) -> bool:
    """Tell whether a finding was marked FALSE_POSITIVE and must not weigh on its score.

    The finding is still created so the verdict stays visible and reversible.
    """
    dismissed: frozenset[str] = session.info.get(_DISMISSED_FINGERPRINTS_KEY, frozenset())
    return finding.fingerprint in dismissed


def add_finding_with_recommendation(
    session: Session, finding: Finding, recommendation_text: str
) -> Finding:
    """Add a Finding and its Recommendation together, in the same transaction.

    A Recommendation FKs to the Finding it belongs to, so the Finding must be
    flushed first to get its id assigned without ending the transaction (the
    caller is still free to commit whenever it commits the rest of its work).
    """
    session.add(finding)
    session.flush()
    session.add(Recommendation(finding_id=persisted_id(finding), text=recommendation_text))
    return finding


def add_repo_level_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    severity: FindingSeverity,
    description: str,
    recommendation_text: str,
    fingerprint_label: str,
) -> Finding:
    """Add a file-less Finding explaining a whole-repo score, with its Recommendation.

    The fingerprint is keyed on `fingerprint_label` only, never on `description` or
    `severity`: both move with the measured value between audits, which would
    otherwise drop a human verdict carried forward on the finding.
    """
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            severity=severity,
            description=description,
            fingerprint=compute_fingerprint(
                criterion.stable_id, FindingSeverity.INFO, None, fingerprint_label
            ),
            confidence=Confidence.MEDIUM,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        recommendation_text,
    )


def add_tool_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    *,
    severity: FindingSeverity,
    description: str,
    recommendation_text: str,
    confidence: Confidence,
    file: str | None = None,
    line: int | None = None,
) -> Finding:
    """Add an OPEN, unreviewed Finding tied to a ToolResult, fingerprinted on its description."""
    return add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=severity,
            description=description,
            file=file,
            line=line,
            fingerprint=compute_fingerprint(criterion.stable_id, severity, file, description),
            confidence=confidence,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        recommendation_text,
    )


def save_criterion_score(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    value: float,
    confidence: Confidence,
) -> Score:
    """Persist and return a criterion-level Score, committing the session."""
    score = Score(
        scoring_run_id=persisted_id(scoring_run),
        criterion_id=criterion.id,
        level=ScoreLevel.CRITERION,
        value=value,
        confidence=confidence,
    )
    session.add(score)
    session.commit()
    session.refresh(score)
    return score


def save_na_score(
    session: Session, scoring_run: ScoringRun, criterion: Criterion, reason: str
) -> Score:
    """Persist a criterion as not applicable, with the reason shown in the report."""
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


def band_value(measure: float, bands: tuple[tuple[float, float], ...], above_value: float) -> float:
    """Map a measure to the value of the first band whose upper bound it doesn't exceed.

    `bands` holds (upper_bound, value) pairs in ascending bound order; `above_value`
    applies when the measure exceeds every bound.
    """
    for upper_bound, value in bands:
        if measure <= upper_bound:
            return value
    return above_value


# Highest score a severity allows (ADR 0015); the number of items lowers it by less than 2.
HIGHEST_SCORE_BY_SEVERITY = {
    FindingSeverity.LOW: 8.0,
    FindingSeverity.MEDIUM: 6.0,
    FindingSeverity.HIGH: 4.0,
    FindingSeverity.CRITICAL: 2.0,
}
# Score left when every remaining vulnerability has no upstream fix, whatever their number.
UNFIXED_ONLY_SCORE = 8.0


def graduated_score(highest: float, item_count: int) -> float:
    """Place a score between `highest` (one item) and `highest - 2`, never reached (ADR 0015)."""
    if item_count == 0:
        return 10.0
    return highest - 2 * (item_count - 1) / (item_count + 3)


def severity_score(severities: Collection[FindingSeverity], item_count: int) -> float:
    """Graduated score of `item_count` items to fix, whose worst severity sets the range."""
    highest = min((HIGHEST_SCORE_BY_SEVERITY[s] for s in severities), default=10.0)
    return graduated_score(highest, item_count)


def worst_of(
    results: Iterable[tuple[float, Confidence] | None],
) -> tuple[float, Confidence] | None:
    """Return the lowest-valued (value, confidence) pair, skipping None entries.

    Consumes the whole iterable, so every per-tool scoring call still runs. On a tie
    the first pair wins. Returns None when no pair was produced.
    """
    return min((r for r in results if r is not None), key=itemgetter(0), default=None)


def score_pass_rate(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    relevant: list[ToolResult],
    score_files: Callable[[Session, ScoringRun, Criterion, ToolResult], tuple[int, int]],
) -> Score | None:
    """Score covered/applicable files summed over `relevant`, with HIGH confidence.

    Returns None when there is no relevant result or no applicable file.
    """
    covered = 0
    applicable = 0
    for tool_result in relevant:
        file_covered, file_applicable = score_files(session, scoring_run, criterion, tool_result)
        covered += file_covered
        applicable += file_applicable

    if applicable == 0:
        return None
    return save_criterion_score(
        session, scoring_run, criterion, (covered / applicable) * 10, Confidence.HIGH
    )


def get_repository_path(session: Session, scoring_run: ScoringRun) -> Path:
    """Resolve the on-disk path of the repository being scored.

    For normalizers that read the audited repo's own files directly (no
    ToolRunner/ToolResult involved), unlike every other normalizer in this module.

    Note: normalizers using this helper read the repository's current on-disk state
    at score time, which may differ from the commit the audit ran against if the
    repository has moved to a different commit or been locally modified since.
    """
    audit = session.get(Audit, scoring_run.audit_id)
    assert audit is not None
    repository = session.get(Repository, audit.repository_id)
    assert repository is not None
    return Path(repository.path)


def read_source_line(target_path: Path, file: str | None, line: int | None) -> str | None:
    """Read the exact text of a flagged source line, for a fingerprint label
    component when the underlying tool gives no better per-instance
    identifier (e.g. Vulture, Hadolint -- see
    docs/work-in-progress/finding-fingerprint-design.md). The caller hashes
    the resulting label as part of the overall fingerprint; this just reads
    text, it doesn't hash anything itself.

    Same staleness caveat as `get_repository_path`: reads the repository's
    *current* on-disk state, which may not exactly match what the tool saw
    if the repo has since changed. Returns None (never raises) when the
    file/line can't be read, so a finding still gets a fingerprint -- just
    one less precisely disambiguated -- rather than crashing the run.
    """
    if file is None or line is None:
        return None
    try:
        lines = (target_path / file).read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None
    if not 1 <= line <= len(lines):
        return None
    return lines[line - 1].strip()


def score_design_doc_evidence(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_results: list[ToolResult],
    *,
    missing_description: str,
    missing_recommendation: str,
    trivial_description: Callable[[str, int], str],
    trivial_recommendation: Callable[[str], str],
) -> Score | None:
    """Score a criterion from the design-doc-presence evidence (DESIGN.md/ARCHITECTURE.md/ADR).

    Used by criterion 1.2; 8.2 refers to it (ADR 0015).
    """
    relevant = [
        r for r in tool_results if r.tool_name == "design-doc-presence" and r.exit_code == 0
    ]
    if not relevant:
        return None

    tool_result = relevant[0]
    found_path = tool_result.raw_output.get("found_path")
    non_blank_lines = tool_result.raw_output.get("non_blank_lines", 0)

    if found_path is None:
        value = 0.0
        _add_design_doc_finding(
            session,
            scoring_run,
            criterion,
            tool_result,
            missing_description,
            missing_recommendation,
            missing_description,
        )
    elif non_blank_lines >= DESIGN_DOC_NON_TRIVIAL_LINE_THRESHOLD:
        value = 10.0
    else:
        value = 6.0
        _add_design_doc_finding(
            session,
            scoring_run,
            criterion,
            tool_result,
            trivial_description(found_path, non_blank_lines),
            trivial_recommendation(found_path),
            # Normalized label, deliberately without `non_blank_lines`: the line
            # count fluctuates on nearly every edit even while the doc stays
            # "trivial", which would otherwise churn this finding's fingerprint
            # and silently drop any human verdict set on it.
            f"design-doc-trivial:{found_path}",
        )

    return save_criterion_score(session, scoring_run, criterion, value, Confidence.MEDIUM)


def _add_design_doc_finding(
    session: Session,
    scoring_run: ScoringRun,
    criterion: Criterion,
    tool_result: ToolResult,
    description: str,
    recommendation_text: str,
    label: str,
) -> None:
    add_finding_with_recommendation(
        session,
        Finding(
            scoring_run_id=persisted_id(scoring_run),
            criterion_id=persisted_id(criterion),
            tool_result_id=tool_result.id,
            severity=FindingSeverity.LOW,
            description=description,
            fingerprint=compute_fingerprint(criterion.stable_id, FindingSeverity.LOW, None, label),
            confidence=Confidence.MEDIUM,
            status=FindingStatus.OPEN,
            human_verdict=HumanVerdict.UNREVIEWED,
        ),
        recommendation_text,
    )


def has_success_payload(tool_result: ToolResult, payload_key: str) -> bool:
    """Tell whether a ToolResult carries a real, successfully parsed payload.

    Security runners whose exit code is non-zero on findings (pip-audit, pnpm,
    composer) cannot be filtered on exit code alone, so success is signalled by the
    presence of the parsed payload list under `payload_key`. A failed run (orchestrator
    crash record, unparsable tool output, tool-reported error) omits that key or sets
    an `error` key, and must be treated as missing data rather than as a clean result.
    """
    if tool_result.exit_code == CRASHED_EXIT_CODE:
        return False
    raw_output = tool_result.raw_output
    if not isinstance(raw_output, dict) or "error" in raw_output:
        return False
    return isinstance(raw_output.get(payload_key), list)


_PROD_COMPOSE_CANDIDATES = (
    "docker-compose.prod.yml",
    "docker-compose.production.yml",
    "compose.prod.yml",
    "compose.prod.yaml",
)


def find_prod_compose(target_path: Path) -> Path | None:
    """Find the repository's production Docker Compose file, if any.

    Shared by criteria 7.2 (D11) and 9.3, which both use its presence as the
    signal for "this repo deploys a long-lived service" -- 9.3's health-check
    criterion is N/A using the same reasoning D11 already established for 7.2.
    """
    for candidate in _PROD_COMPOSE_CANDIDATES:
        candidate_path = target_path / candidate
        if candidate_path.is_file():
            return candidate_path
    return None


_PACKAGE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+")


def _package_name(spec: str) -> str:
    match = _PACKAGE_NAME_PATTERN.match(spec.strip())
    return match.group(0).lower() if match else ""


def _pyproject_dependency_names(data: dict[str, object]) -> set[str]:
    return _pep621_dependency_names(data) | _poetry_dependency_names(data)


def _pep621_dependency_names(data: dict[str, object]) -> set[str]:
    names: set[str] = set()
    project = data.get("project")
    if not isinstance(project, dict):
        return names
    dependencies = project.get("dependencies")
    if isinstance(dependencies, list):
        names.update(_package_name(dep) for dep in dependencies if isinstance(dep, str))
    optional = project.get("optional-dependencies")
    if isinstance(optional, dict):
        for group in optional.values():
            if isinstance(group, list):
                names.update(_package_name(dep) for dep in group if isinstance(dep, str))
    return names


def _poetry_dependency_names(data: dict[str, object]) -> set[str]:
    tool = data.get("tool")
    if not isinstance(tool, dict):
        return set()
    poetry = tool.get("poetry")
    if not isinstance(poetry, dict):
        return set()
    dependencies = poetry.get("dependencies")
    if not isinstance(dependencies, dict):
        return set()
    return {key.lower() for key in dependencies}


def python_dependency_names(candidate_dirs: list[Path]) -> set[str]:
    """Collect dependency names declared in pyproject.toml/requirements.txt.

    Searches every candidate directory (typically the repo root plus one level
    of subprojects from discover_subprojects) since a monorepo keeps its
    manifest below the root, not at it.
    """
    names: set[str] = set()
    for directory in candidate_dirs:
        pyproject_path = directory / "pyproject.toml"
        if pyproject_path.is_file():
            try:
                data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
            except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
                data = None
            if isinstance(data, dict):
                names.update(_pyproject_dependency_names(data))

        requirements_path = directory / "requirements.txt"
        if requirements_path.is_file():
            try:
                lines = requirements_path.read_text(encoding="utf-8").splitlines()
            except OSError, UnicodeDecodeError:
                lines = []
            names.update(
                _package_name(line)
                for line in lines
                if line.strip() and not line.strip().startswith("#")
            )
    return names


def _read_json_object(path: Path) -> dict[str, object] | None:
    """Read a JSON file holding an object, or None when missing, unreadable or not an object."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def npm_dependency_names(candidate_dirs: list[Path]) -> set[str]:
    """Collect dependency names declared in package.json's dependencies/devDependencies."""
    names: set[str] = set()
    for directory in candidate_dirs:
        data = _read_json_object(directory / "package.json")
        if data is None:
            continue
        for key in ("dependencies", "devDependencies"):
            section = data.get(key)
            if isinstance(section, dict):
                names.update(k.lower() for k in section)
    return names


def composer_dependency_names(candidate_dirs: list[Path]) -> set[str]:
    """Collect dependency names declared in composer.json's require/require-dev."""
    names: set[str] = set()
    for directory in candidate_dirs:
        data = _read_json_object(directory / "composer.json")
        if data is None:
            continue
        for key in ("require", "require-dev"):
            section = data.get(key)
            if isinstance(section, dict):
                names.update(k.lower() for k in section)
    return names


_SOURCE_EXTENSIONS = frozenset({".py", ".js", ".ts", ".jsx", ".tsx", ".php"})
# Matches the _SKIP_DIRNAMES set already used by ruff_runner.py/mypy_runner.py/
# static_loc_runner.py/hadolint_runner.py/integration_test_runner.py for the same
# target_path -- .venv and __pycache__ are mandatory here too, not just node_modules/
# vendor, since target_path is a developer's live checkout, not a fresh clone.
_EXCLUDED_SOURCE_DIRNAMES = frozenset(
    {"node_modules", "vendor", ".git", "dist", "build", ".venv", "__pycache__"}
)


def iter_source_files(
    target_path: Path, extensions: frozenset[str] = _SOURCE_EXTENSIONS
) -> Iterator[Path]:
    """Walk the repo's own source files, pruning vendored/build directories during
    the walk itself (not filtering results after rglob), so node_modules/.venv/vendor
    are never recursed into at all.

    Shared by criteria 9.1, 9.2 and 9.3, which grep source text for a simple
    marker (a JSON log formatter, a DSN assignment, a health-check route path)
    rather than parsing per-framework syntax. `extensions` selects the file
    suffixes to yield (9.1 also reads `.env.example` templates).
    """
    for dirpath, dirnames, filenames in target_path.walk(top_down=True):
        dirnames[:] = [name for name in dirnames if name not in _EXCLUDED_SOURCE_DIRNAMES]
        for filename in filenames:
            if Path(filename).suffix in extensions:
                yield dirpath / filename
