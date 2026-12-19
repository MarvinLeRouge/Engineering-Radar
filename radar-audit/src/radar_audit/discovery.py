"""Detection of the stacked subprojects inside an audited repository."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

_MANIFEST_STACKS: dict[str, str] = {
    "pyproject.toml": "python",
    "requirements.txt": "python",
    "package.json": "javascript",
    "composer.json": "php",
}


@dataclass(frozen=True)
class SubProject:
    """A subproject directory paired with the stack detected from its manifest files."""

    path: Path
    stack: str


def discover_subprojects(repo_path: Path) -> list[SubProject]:
    """List the repo root, its visible child directories and its declared JS workspace
    members (any depth) that contain a stack manifest."""
    subprojects = [SubProject(path=repo_path, stack=stack) for stack in _manifests_at(repo_path)]

    children = sorted(p for p in repo_path.iterdir() if p.is_dir() and not p.name.startswith("."))
    members = [m for m in _workspace_members(repo_path) if m not in children]
    for directory in children + members:
        subprojects.extend(
            SubProject(path=directory, stack=stack) for stack in _manifests_at(directory)
        )

    if not subprojects:
        return [SubProject(path=repo_path, stack="unknown")]

    return subprojects


def _manifests_at(directory: Path) -> list[str]:
    stacks: list[str] = []
    for manifest_name, stack in _MANIFEST_STACKS.items():
        if (directory / manifest_name).is_file() and stack not in stacks:
            stacks.append(stack)
    return stacks


def _workspace_members(repo_path: Path) -> list[Path]:
    """Directories declared as pnpm, npm or yarn workspace members, sorted, inside the repo."""
    patterns = _workspace_patterns(repo_path)
    included = {path for p in patterns if not p.startswith("!") for path in _expand(repo_path, p)}
    excluded = {path for p in patterns if p.startswith("!") for path in _expand(repo_path, p[1:])}
    return sorted(included - excluded)


def _workspace_patterns(repo_path: Path) -> list[str]:
    pnpm_file = repo_path / "pnpm-workspace.yaml"
    declared = _pnpm_packages(pnpm_file) if pnpm_file.is_file() else _npm_workspaces(repo_path)
    if not isinstance(declared, list):
        return []
    return [p.strip() for p in declared if isinstance(p, str) and p.strip()]


def _pnpm_packages(pnpm_file: Path) -> object:
    try:
        data = yaml.safe_load(pnpm_file.read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, yaml.YAMLError:
        return None
    return data.get("packages") if isinstance(data, dict) else None


def _npm_workspaces(repo_path: Path) -> object:
    try:
        data = json.loads((repo_path / "package.json").read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, json.JSONDecodeError:
        return None
    declared = data.get("workspaces") if isinstance(data, dict) else None
    # Yarn's object form: {"packages": [...], "nohoist": [...]}.
    return declared.get("packages") if isinstance(declared, dict) else declared


def _expand(repo_path: Path, pattern: str) -> list[Path]:
    """Directories matching `pattern`, walked with node_modules and dot directories pruned
    (a `**` pattern would otherwise enumerate every installed package before filtering)."""
    root = repo_path.resolve()
    members = []
    for current, dirnames, _ in os.walk(repo_path):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "node_modules")
        for name in dirnames:
            candidate = Path(current) / name
            relative = PurePosixPath(candidate.relative_to(repo_path).as_posix())
            # A symlink may point outside the repository: only real in-repo directories count.
            if relative.full_match(pattern.strip("/")) and candidate.resolve().is_relative_to(root):
                members.append(candidate)
    return members
