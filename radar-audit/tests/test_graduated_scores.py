"""Graduated severity score (ADR 0015), on the formula and on the six criteria using it."""

import pytest
from radar_audit.normalizers import CRITERION_NORMALIZERS
from radar_audit.normalizers.shared import (
    get_criterion,
    get_or_create_scoring_run,
    graduated_score,
)
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.repository import Repository


@pytest.mark.parametrize("highest", [8.0, 6.0, 4.0, 2.0])
def test_graduated_score_boundaries(highest):
    assert graduated_score(highest, 0) == 10.0
    assert graduated_score(highest, 1) == highest
    assert graduated_score(highest, 5) == highest - 1

    scores = [graduated_score(highest, n) for n in range(1, 500)]
    assert scores == sorted(scores, reverse=True)
    assert len(set(scores)) == len(scores)
    assert graduated_score(highest, 100_000) > highest - 2


def _radon(*complexities):
    blocks = [
        {"type": "function", "name": f"f{i}", "complexity": c} for i, c in enumerate(complexities)
    ]
    return ("radon-cc", {"src/a.py": blocks})


def _pnpm(*vulnerabilities):
    items = [
        {"id": str(i), "package": package, "severity": severity, "fix_available": fix}
        for i, (package, severity, fix) in enumerate(vulnerabilities)
    ]
    return ("pnpm-audit", {"manifest_found": True, "vulnerabilities": items})


def _gitleaks(*files):
    items = [
        {"rule": "aws-key", "file": file, "line": i, "match": f"secret-{i}"}
        for i, file in enumerate(files)
    ]
    return ("gitleaks", {"findings": items})


def _semgrep(*severities):
    items = [
        {
            "check_id": "rule",
            "path": "src/a.py",
            "start": {"line": i},
            "extra": {"severity": severity, "message": "m", "fingerprint": f"fp-{i}"},
        }
        for i, severity in enumerate(severities)
    ]
    return ("semgrep", {"results": items})


def _trivy(*vulnerabilities):
    items = [
        {"id": f"CVE-{i}", "pkg": package, "severity": severity, "fix_version": fix}
        for i, (package, severity, fix) in enumerate(vulnerabilities)
    ]
    return ("trivy-image", {"image_found": True, "image": "x", "vulnerabilities": items})


def _hadolint(*levels):
    items = [
        {"code": f"DL{i}", "message": "m", "level": level, "line": i}
        for i, level in enumerate(levels)
    ]
    return ("hadolint", {"dockerfiles": [{"path": "Dockerfile", "findings": items}]})


COMPLEXITY = ("Code quality", "Cyclomatic complexity")
DEPENDENCIES = ("Security", "Dependency vulnerabilities (CVE)")
SECRETS = ("Security", "Secrets in tracked history")
SAST = ("Security", "SAST findings")
IMAGES = ("Security", "Container image vulnerabilities")
DOCKERFILES = ("Security", "Dockerfile hardening")


@pytest.mark.parametrize(
    ("criterion_key", "results", "expected"),
    [
        *[
            (COMPLEXITY, [_radon(worst)], score)
            for worst, score in [
                (10, 10),
                (11, 8),
                (20, 8),
                (21, 6),
                (30, 6),
                (31, 4),
                (40, 4),
                (41, 2),
            ]
        ],
        (COMPLEXITY, [_radon(20, 12, 11, 11, 11, 3)], 7),
        # Each sub-project is scored on its own functions, the worst one sets the score.
        (COMPLEXITY, [_radon(12), _radon(25)], 6),
        (DEPENDENCIES, [_pnpm(("glob", "LOW", True))], 8),
        (DEPENDENCIES, [_pnpm(("glob", "LOW", True), ("glob", "HIGH", True))], 4),
        (DEPENDENCIES, [_pnpm(("a", "HIGH", True), ("b", "LOW", True))], 3.6),
        (DEPENDENCIES, [_pnpm(("a", "MEDIUM", True)), _pnpm(("a", "MEDIUM", True))], 5.6),
        (DEPENDENCIES, [_pnpm(("a", "CRITICAL", False), ("b", "HIGH", False))], 8),
        (DEPENDENCIES, [_pnpm(("a", "CRITICAL", False), ("b", "MEDIUM", True))], 6),
        (SECRETS, [_gitleaks("a.py")], 2),
        (SECRETS, [_gitleaks("a.py", "b.py", "c.py", "d.py", "e.py")], 1),
        (SAST, [_semgrep("CRITICAL")], 2),
        (SAST, [_semgrep("HIGH")], 4),
        (SAST, [_semgrep("LOW")], 8),
        (SECRETS, [_gitleaks(".env.prod.example", ".env.dev.example")], 8),
        (SECRETS, [_gitleaks("a.py", ".env.prod.example")], 2),
        (SAST, [_semgrep("INFO")], 8),
        (SAST, [_semgrep("WARNING", "INFO", "INFO", "INFO", "INFO")], 5),
        (SAST, [_semgrep("ERROR", "WARNING")], 3.6),
        (IMAGES, [_trivy(("a", "HIGH", "1"), ("a", "HIGH", "2"))], 4),
        (IMAGES, [_trivy(("a", "HIGH", "1")), _trivy(("a", "HIGH", "1"))], 3.6),
        (IMAGES, [_trivy(("a", "HIGH", "1"), ("b", "CRITICAL", None))], 4),
        (IMAGES, [_trivy(("a", "HIGH", None), ("b", "CRITICAL", None))], 8),
        (DOCKERFILES, [_hadolint("info")], 8),
        (DOCKERFILES, [_hadolint("style", "info", "info", "info", "info")], 7),
        (DOCKERFILES, [_hadolint("warning", "info")], 5.6),
        (DOCKERFILES, [_hadolint("error")], 4),
    ],
)
def test_criterion_score(db_session, criterion_key, results, expected):
    repo = Repository(name="repo", path="/tmp/graduated-scores")
    db_session.add(repo)
    db_session.commit()
    audit = Audit(repository_id=repo.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    version = seed_taxonomy(db_session)
    scoring_run = get_or_create_scoring_run(db_session, audit, version)
    tool_results = [
        ToolResult(
            audit_id=audit.id,
            subproject_path=f"sub{i}",
            tool_name=name,
            tool_version="1",
            command="stub",
            raw_output=raw_output,
            exit_code=0,
            duration_ms=1,
        )
        for i, (name, raw_output) in enumerate(results)
    ]
    db_session.add_all(tool_results)
    db_session.commit()

    score = CRITERION_NORMALIZERS[criterion_key](
        db_session, scoring_run, get_criterion(db_session, version.id, *criterion_key), tool_results
    )

    assert score.value == pytest.approx(expected)
