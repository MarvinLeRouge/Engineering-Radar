"""Heuristic runner that classifies test files as integration or unit tests."""

from __future__ import annotations

import ast
import json
import re
import time
from pathlib import Path
from typing import Literal

from radar_audit.runner import RawToolOutput
from radar_audit.runners.api_routes import PrefixCache, declared_groups, reached_groups
from radar_audit.runners.integration_signals import (
    FixtureCache,
    js_signal,
    php_signal,
    python_signal,
)
from radar_audit.runners.shared import is_skipped

_PLAYWRIGHT_IMPORT = re.compile(r"""(from\s+|require\(\s*)['"]@playwright/test['"]""")
_JS_SUFFIXES = frozenset({".js", ".ts", ".jsx", ".tsx"})
_E2E_DIRNAMES = frozenset({"e2e", "smoke"})
_TEST_DIRNAMES = frozenset({"test", "tests", "__tests__"})
# Client-side only: full-stack frameworks (Next, Nuxt, Astro) can serve API routes.
_FRONTEND_FRAMEWORKS = frozenset({"vue", "react", "svelte", "@angular/core"})
_SERVER_FRAMEWORKS = frozenset({"fastify", "express", "@nestjs/core", "koa", "hono"})


class IntegrationTestRunner:
    """Cross-stack filesystem heuristic classifying test files as integration or unit
    (criterion 3.2). No tool produces this signal directly -- see design spec §3.
    Runs once per repo (scope="repo"): a monorepo's backend Python/JS/PHP test files are
    combined into one figure; e2e, smoke and frontend test files are counted apart.
    """

    tool_name = "integration-test-heuristic"
    tool_version = "2.1.0"
    supported_stacks: frozenset[str] = frozenset({"python", "javascript", "php"})
    scope: Literal["repo", "subproject"] = "repo"
    timeout_s = 30

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Classifies each test file as integration or unit, keeping the signal that decided,
        and lists the API route groups the code declares and integration tests reach."""
        start = time.monotonic()
        paths = walk_files(target_path, exclude_paths)
        declared = _declared_route_groups([p for p in paths if not is_test_file(p)], target_path)
        files, excluded = _classify_tests([p for p in paths if is_test_file(p)], target_path)
        reached = _reached_route_groups(files, target_path)

        duration_ms = int((time.monotonic() - start) * 1000)
        return RawToolOutput(
            command=f"integration-test-walk {target_path}",
            raw_output={
                "total_test_files": len(files),
                "integration_test_files": sum(1 for f in files if f["is_integration"]),
                "excluded": excluded,
                "files": files,
                "route_groups": sorted(declared),
                "reached_route_groups": sorted(declared & reached),
            },
            exit_code=0,
            duration_ms=duration_ms,
        )


def walk_files(target_path: Path, exclude_paths: list[Path]) -> list[Path]:
    return [
        p
        for p in sorted(target_path.rglob("*"))
        if p.is_file() and not is_skipped(p, target_path, exclude_paths)
    ]


def _reached_route_groups(files: list[dict[str, object]], target_path: Path) -> set[str]:
    reached: set[str] = set()
    for entry in files:
        if entry["is_integration"]:
            reached |= reached_groups(_read(target_path / str(entry["path"])))
    return reached


def _declared_route_groups(source_files: list[Path], target_path: Path) -> set[str]:
    """API route groups declared by source files outside test directories."""
    prefix_cache: PrefixCache = {}
    package_cache: dict[Path, frozenset[str]] = {}
    declared: set[str] = set()
    for file_path in source_files:
        if _TEST_DIRNAMES & {part.lower() for part in file_path.relative_to(target_path).parts}:
            continue
        # A frontend's HTTP client or router (`router.get('/users')`) declares no API.
        if _exclusion_reason(file_path, target_path, package_cache) is not None:
            continue
        declared |= declared_groups(file_path, _read(file_path), prefix_cache)
    return declared


def _classify_tests(
    test_files: list[Path], target_path: Path
) -> tuple[list[dict[str, object]], dict[str, int]]:
    """Backend test files with their integration signal, and the counts left out."""
    files: list[dict[str, object]] = []
    excluded = {"e2e_or_smoke": 0, "frontend": 0}
    package_cache: dict[Path, frozenset[str]] = {}
    fixture_cache: FixtureCache = {}
    for file_path in test_files:
        # e2e has its own criterion, and frontend tests would dilute the backend ratio.
        reason = _exclusion_reason(file_path, target_path, package_cache)
        if reason is not None:
            excluded[reason] += 1
            continue
        signal = _signal(file_path, target_path, fixture_cache)
        files.append(
            {
                "path": str(file_path.relative_to(target_path)),
                "is_integration": signal is not None,
                "signal": signal,
            }
        )
    return files, excluded


def is_test_file(file_path: Path) -> bool:
    name, stem, suffix = file_path.name, file_path.stem, file_path.suffix
    if suffix == ".py":
        return name.startswith("test_") or name.endswith("_test.py")
    if suffix in _JS_SUFFIXES:
        # `.e2e-spec` is NestJS's name for its in-process HTTP tests (supertest).
        return ".test" in stem or ".spec" in stem or stem.endswith(".e2e-spec")
    if suffix == ".php":
        return name.endswith("Test.php") and "tests" in {p.lower() for p in file_path.parts}
    return False


def _signal(file_path: Path, target_path: Path, fixture_cache: FixtureCache) -> str | None:
    """Why a test file is an integration test (its location, name, marker, or the real
    dependency it reaches), or None for a unit test."""
    parts = file_path.relative_to(target_path).parts
    suffix = file_path.suffix
    if "integration" in parts or (suffix == ".php" and "Feature" in parts):
        return "directory"
    if suffix in _JS_SUFFIXES and (
        ".integration.test" in file_path.name or ".integration.spec" in file_path.name
    ):
        return "name"
    source = _read(file_path)
    if suffix == ".py":
        if _has_integration_marker(source):
            return "marker"
        return python_signal(file_path, source, target_path, fixture_cache)
    if suffix in _JS_SUFFIXES:
        return js_signal(source)
    return php_signal(source)


def _exclusion_reason(
    file_path: Path, target_path: Path, package_cache: dict[Path, frozenset[str]]
) -> str | None:
    """Why a test file stays out of the backend ratio, or None when it counts."""
    directories = {part.lower() for part in file_path.relative_to(target_path).parts[:-1]}
    if _E2E_DIRNAMES & directories:
        return "e2e_or_smoke"
    if file_path.suffix == ".py" or file_path.suffix == ".php":
        return None
    if _PLAYWRIGHT_IMPORT.search(_read(file_path)):
        return "e2e_or_smoke"
    directory = file_path.parent
    if directory not in package_cache:
        package_cache[directory] = nearest_package_dependencies(directory, target_path)
    dependencies = package_cache[directory]
    if dependencies & _FRONTEND_FRAMEWORKS and not dependencies & _SERVER_FRAMEWORKS:
        return "frontend"
    return None


def _read(file_path: Path) -> str:
    try:
        return file_path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return ""


def _has_integration_marker(source: str) -> bool:
    """A `pytest.mark.integration` decorator, or a module-level `pytestmark` holding it;
    the marker written in a string or a comment does not count."""
    try:
        tree = ast.parse(source)
    except SyntaxError, ValueError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if any(_is_integration_mark(d) for d in node.decorator_list):
                return True
    for statement in tree.body:
        value = _pytestmark_value(statement)
        if value is not None and any(_is_integration_mark(n) for n in ast.walk(value)):
            return True
    return False


def _pytestmark_value(statement: ast.stmt) -> ast.expr | None:
    if isinstance(statement, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == "pytestmark" for t in statement.targets
    ):
        return statement.value
    if (
        isinstance(statement, ast.AnnAssign)
        and isinstance(statement.target, ast.Name)
        and statement.target.id == "pytestmark"
    ):
        return statement.value
    return None


def _is_integration_mark(node: ast.AST) -> bool:
    if isinstance(node, ast.Call):
        node = node.func
    return ast.unparse(node) == "pytest.mark.integration"


def nearest_package_dependencies(directory: Path, target_path: Path) -> frozenset[str]:
    """Dependency names of the package.json closest to `directory`, within the repository."""
    while True:
        package_json = directory / "package.json"
        if package_json.is_file():
            return _package_dependencies(package_json)
        if directory == target_path or target_path not in directory.parents:
            return frozenset()
        directory = directory.parent


def _package_dependencies(package_json: Path) -> frozenset[str]:
    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, json.JSONDecodeError:
        return frozenset()
    if not isinstance(data, dict):
        return frozenset()
    names: set[str] = set()
    for key in ("dependencies", "devDependencies"):
        section = data.get(key)
        if isinstance(section, dict):
            names.update(section)
    return frozenset(names)
