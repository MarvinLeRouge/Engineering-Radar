"""Runner for vulture, which detects dead code in Python projects."""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any, Literal

from radar_audit.runner import RawToolOutput
from radar_audit.runners.shared import (
    SKIP_GLOB_SUFFIXES,
    relativize_file_field,
    run_timed,
    tool_output,
)
from radar_audit.runners.vulture_filters import drop_framework_findings
from radar_audit.scope import MIGRATIONS, exclusion_glob, out_of_scope_paths

# Symbols a framework wires by decorator or reads by name are used even if no code calls them.
# Route patterns match the verb, not the variable name, so any router name is covered.
_IGNORE_DECORATORS = ",".join(
    (
        "@app.command",
        "@app.callback",
        "@*.get",
        "@*.post",
        "@*.put",
        "@*.patch",
        "@*.delete",
        "@*.api_route",
        "@*.websocket",
        "@*.exception_handler",
        "@*.middleware",
        "@*.on_event",
        "@model_validator",
        "@field_validator",
        "@validator",
        "@root_validator",
    )
)
_IGNORE_NAMES = "model_config,__*__"
_LINE_PATTERN = re.compile(
    r"^(?P<file>.+):(?P<line>\d+): unused (?P<kind>\S+) '(?P<name>[^']+)' "
    r"\((?P<confidence>\d+)% confidence\)$"
)
_UNREACHABLE_CODE_PATTERN = re.compile(
    r"^(?P<file>.+):(?P<line>\d+): unreachable code after '(?P<after>[^']+)' "
    r"\((?P<confidence>\d+)% confidence\)$"
)


class VultureRunner:
    """Runs vulture's dead-code detection (criterion 5.2, Python)."""

    tool_name = "vulture"
    tool_version = "1.2.0"
    supported_stacks: frozenset[str] = frozenset({"python"})
    scope: Literal["repo", "subproject"] = "subproject"
    # Tests stay analyzed: code used only by tests is not dead (dead_code drops test findings).
    excluded_zones = frozenset({MIGRATIONS})
    timeout_s = 30

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Runs vulture over the target with audit ignore decorators and parses its findings."""
        # Workspace members are analyzed too, so a name only they use is not reported dead.
        members = _workspace_members(target_path)
        completed, duration_ms, command = self._vulture(target_path, members, exclude_paths)
        if completed.returncode == 1 and members:
            # Exit 1 is unparsable input: a broken member must not cost the target its score.
            completed, duration_ms, command = self._vulture(target_path, [], exclude_paths)

        # Members are audited on their own: only the target's findings belong to this run.
        findings = [
            f for f in _parse_findings(completed.stdout) if _is_inside(target_path, f["file"])
        ]
        relativize_file_field(findings, target_path)
        kept, filtered = drop_framework_findings(findings, target_path)

        return tool_output(
            command, {"findings": kept, "filtered": filtered}, completed, duration_ms
        )

    def _vulture(
        self, target_path: Path, members: list[Path], exclude_paths: list[Path]
    ) -> tuple[subprocess.CompletedProcess[str], int, list[str]]:
        command = [
            "uvx",
            "vulture",
            str(target_path),
            *(str(member) for member in members),
            "--ignore-decorators",
            _IGNORE_DECORATORS,
            "--ignore-names",
            _IGNORE_NAMES,
            "--exclude",
            ",".join(self._exclusions(target_path, members, exclude_paths)),
        ]

        # vulture prints paths relative to its cwd: pin it so they never depend on the caller.
        completed, duration_ms = run_timed(command, self.timeout_s, cwd=target_path)
        return completed, duration_ms, command

    def _exclusions(
        self, target_path: Path, members: list[Path], exclude_paths: list[Path]
    ) -> list[str]:
        patterns = [
            f"{root}{suffix}" for root in (target_path, *members) for suffix in SKIP_GLOB_SUFFIXES
        ]
        excluded = [
            *exclude_paths,
            *(
                path
                for member in members
                for path in out_of_scope_paths(member, self.excluded_zones)
            ),
        ]
        patterns.extend(exclusion_glob(path, path, "/*") for path in excluded)
        return patterns


def _parse_findings(stdout: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        stripped = line.strip()
        match = _LINE_PATTERN.match(stripped)
        if match:
            findings.append(
                {
                    "file": match.group("file"),
                    "line": int(match.group("line")),
                    "kind": match.group("kind"),
                    "name": match.group("name"),
                    "confidence": int(match.group("confidence")),
                }
            )
            continue
        unreachable_match = _UNREACHABLE_CODE_PATTERN.match(stripped)
        if unreachable_match:
            findings.append(
                {
                    "file": unreachable_match.group("file"),
                    "line": int(unreachable_match.group("line")),
                    "kind": "unreachable_code",
                    "name": None,
                    "confidence": int(unreachable_match.group("confidence")),
                }
            )
    return findings


def _workspace_members(target_path: Path) -> list[Path]:
    """The other members of the uv workspace holding `target_path`, from the
    `[tool.uv.workspace] members` globs of the repository root's pyproject.toml.

    shortcut: the root package itself, `exclude` globs and a workspace below the repository
    root are not read, and a root-level target keeps its members excluded (they are
    subprojects audited on their own); upgrade if a repo shows dead code used from there.
    """
    root = next((d for d in (target_path, *target_path.parents) if (d / ".git").exists()), None)
    if root is None:
        return []
    target = target_path.resolve()
    return sorted(
        {
            member.resolve()
            for pattern in _workspace_globs(root / "pyproject.toml")
            for member in root.glob(pattern)
            if member.is_dir() and member.resolve() != target
        }
    )


def _workspace_globs(pyproject: Path) -> list[str]:
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return []
    members: object = data
    for key in ("tool", "uv", "workspace", "members"):
        members = members.get(key) if isinstance(members, dict) else None
    if not isinstance(members, list):
        return []
    # Patterns reaching outside the repository (absolute, `..`) or empty are not members.
    return [
        m
        for m in members
        if isinstance(m, str) and m and not m.startswith("/") and ".." not in Path(m).parts
    ]


def _is_inside(target_path: Path, file: str) -> bool:
    return (target_path / file).resolve().is_relative_to(target_path.resolve())
