"""Heuristic runner listing HTTP routes and whether an access check applies to them (4.6a)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from radar_audit.runner import RawToolOutput
from radar_audit.runners.integration_test_runner import (
    is_test_file,
    nearest_package_dependencies,
    walk_files,
)
from radar_audit.runners.route_auth_common import blank_comments
from radar_audit.runners.route_auth_js import (
    Registration,
    has_global_guard,
    nest_routes,
    registrations,
    server_routes,
)
from radar_audit.runners.route_auth_php import laravel_routes
from radar_audit.runners.route_auth_python import FastApiRoutes

_JS_SUFFIXES = frozenset({".js", ".cjs", ".mjs", ".ts", ".cts", ".mts"})
_TEST_DIRNAMES = frozenset({"test", "tests", "__tests__", "e2e", "smoke"})
_NEST_PACKAGE = "@nestjs/core"
_SERVER_PACKAGES = frozenset({"fastify", "express"})


class RouteAuthRunner:
    """Lists the HTTP routes of FastAPI, NestJS, Fastify, Express and Laravel code, each with
    a status: protected, public (sign-in, health, docs...) or unprotected.

    It tells whether a check is there, never whether the check is right.
    """

    tool_name = "route-auth-heuristic"
    tool_version = "1.0.0"
    supported_stacks: frozenset[str] = frozenset({"python", "javascript", "php"})
    scope: Literal["repo", "subproject"] = "repo"
    timeout_s = 30

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Reads the repository's source files, tests left aside, and lists their routes."""
        start = time.monotonic()
        files = [p for p in walk_files(target_path, exclude_paths) if _is_source(p, target_path)]
        routes = [
            *_python_routes(files, target_path),
            *_js_routes(files, target_path),
            *_php_routes(files, target_path),
        ]
        return RawToolOutput(
            command=f"route-auth-walk {target_path}",
            raw_output={"routes": routes},
            exit_code=0,
            duration_ms=int((time.monotonic() - start) * 1000),
        )


def _is_source(path: Path, target_path: Path) -> bool:
    directories = {part.lower() for part in path.relative_to(target_path).parts[:-1]}
    return not is_test_file(path) and not _TEST_DIRNAMES & directories


def _python_routes(files: list[Path], target_path: Path) -> Iterator[dict[str, object]]:
    sources = {path: _read(path) for path in files if path.suffix == ".py"}
    yield from FastApiRoutes(sources).routes(target_path)


def _js_routes(files: list[Path], target_path: Path) -> Iterator[dict[str, object]]:
    nest: dict[str, str] = {}
    server: dict[str, str] = {}
    for path in files:
        if path.suffix not in _JS_SUFFIXES:
            continue
        dependencies = nearest_package_dependencies(path.parent, target_path)
        if _NEST_PACKAGE in dependencies:
            nest[str(path.relative_to(target_path))] = blank_comments(_read(path))
        elif dependencies & _SERVER_PACKAGES:
            server[str(path.relative_to(target_path))] = blank_comments(_read(path))

    global_guard = any(has_global_guard(source) for source in nest.values())
    for file, source in nest.items():
        yield from nest_routes(source, file, global_guard=global_guard)

    registered: dict[str, Registration] = {}
    for source in server.values():
        registered |= registrations(source)
    for file, source in server.items():
        yield from server_routes(source, file, registered)


def _php_routes(files: list[Path], target_path: Path) -> Iterator[dict[str, object]]:
    for path in files:
        relative = path.relative_to(target_path)
        if path.suffix == ".php" and "routes" in relative.parts:
            yield from laravel_routes(blank_comments(_read(path), php=True), str(relative))


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return ""
