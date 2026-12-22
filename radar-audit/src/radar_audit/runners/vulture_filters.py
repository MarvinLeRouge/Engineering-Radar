"""Drop vulture findings on code a framework uses without a visible call (criterion 5.2).

Vulture sees a name as unused when no code reads it. Three kinds of names are read by a
framework instead: fields of a Pydantic/SQLModel model (serialized, mapped to columns),
the members SQLAlchemy calls on a `TypeDecorator`, and functions a `pyproject.toml`
`[project.scripts]` entry runs. Model bases are resolved by class name through the
analyzed sources (tests left out), so a model inheriting from a project base class counts
too; a class name defined several times counts only if every definition is a model.
"""

from __future__ import annotations

import ast
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from radar_audit.runners.shared import is_skipped
from radar_audit.scope import is_test_path

_MODEL_BASES = frozenset({"BaseModel", "SQLModel", "RootModel", "BaseSettings", "TypedDict"})
_TYPE_DECORATOR = "TypeDecorator"
_TYPE_DECORATOR_MEMBERS = frozenset(
    {
        "impl",
        "cache_ok",
        "process_bind_param",
        "process_result_value",
        "process_literal_param",
        "dialect",
    }
)


@dataclass
class _Class:
    bases: frozenset[str]
    start: int
    end: int
    fields: dict[int, str] = field(default_factory=dict)


@dataclass
class _Sources:
    classes_by_file: dict[str, list[_Class]] = field(default_factory=dict)
    bases_by_name: dict[str, list[frozenset[str]]] = field(default_factory=dict)


def drop_framework_findings(
    findings: list[dict[str, Any]], target_path: Path
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """The findings left once framework-used names are dropped, and the drop count by reason."""
    sources = _index(target_path, {str(f["file"]) for f in findings if f.get("file")})
    entry_points = _entry_points(target_path)
    kept: list[dict[str, Any]] = []
    dropped: Counter[str] = Counter()
    for finding in findings:
        reason = _drop_reason(finding, sources, entry_points)
        if reason is None:
            kept.append(finding)
        else:
            dropped[reason] += 1
    return kept, dict(dropped)


def _drop_reason(
    finding: dict[str, Any], sources: _Sources, entry_points: set[tuple[str, str]]
) -> str | None:
    file, line, name = str(finding.get("file") or ""), finding.get("line"), finding.get("name")
    if not name or not isinstance(line, int):
        return None
    if finding.get("kind") == "function" and _is_entry_point(file, name, entry_points):
        return "entry_point"
    owner = _innermost_class(sources.classes_by_file.get(file, []), line)
    return None if owner is None else _class_member_reason(owner, line, name, sources)


def _class_member_reason(owner: _Class, line: int, name: str, sources: _Sources) -> str | None:
    if owner.fields.get(line) == name and _inherits(owner.bases, _MODEL_BASES, sources):
        return "model_field"
    if name in _TYPE_DECORATOR_MEMBERS and _inherits(
        owner.bases, frozenset({_TYPE_DECORATOR}), sources
    ):
        return "type_decorator"
    return None


def _index(target_path: Path, finding_files: set[str]) -> _Sources:
    """Every class of the analyzed sources by name (to resolve bases), and the classes of
    the files holding findings by line range."""
    sources = _Sources()
    for path in target_path.rglob("*.py"):
        relative = str(path.relative_to(target_path))
        skipped = is_skipped(path, target_path, []) or is_test_path(relative)
        tree = None if skipped else _parse(path)
        if tree is None:
            continue
        classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(_class(node))
                sources.bases_by_name.setdefault(node.name, []).append(classes[-1].bases)
        if relative in finding_files:
            sources.classes_by_file[relative] = classes
    return sources


def _class(node: ast.ClassDef) -> _Class:
    return _Class(
        bases=frozenset(_base_name(base) for base in node.bases),
        start=node.lineno,
        end=node.end_lineno or node.lineno,
        # `ClassVar` constants and `_private` attributes are neither serialized nor columns.
        fields={
            item.lineno: item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign)
            and isinstance(item.target, ast.Name)
            and not item.target.id.startswith("_")
            and _base_name(item.annotation) != "ClassVar"
        },
    )


def _base_name(base: ast.expr) -> str:
    """`pydantic.BaseModel` and `TypeDecorator[str]` give `BaseModel` and `TypeDecorator`."""
    if isinstance(base, ast.Subscript):
        base = base.value
    if isinstance(base, ast.Attribute):
        return base.attr
    return base.id if isinstance(base, ast.Name) else ""


def _innermost_class(classes: list[_Class], line: int) -> _Class | None:
    enclosing = [c for c in classes if c.start <= line <= c.end]
    return max(enclosing, key=lambda c: c.start, default=None)


def _inherits(bases: frozenset[str], targets: frozenset[str], sources: _Sources) -> bool:
    return any(_reaches(base, targets, sources, set()) for base in bases)


def _reaches(name: str, targets: frozenset[str], sources: _Sources, seen: set[str]) -> bool:
    """Whether a class name is one of `targets` or, in every one of its definitions in the
    analyzed sources, inherits from one; an ambiguous or unknown name does not."""
    if name in targets:
        return True
    definitions = sources.bases_by_name.get(name)
    if not definitions or name in seen:
        return False
    seen.add(name)
    return all(
        any(_reaches(base, targets, sources, seen) for base in bases) for bases in definitions
    )


def _entry_points(target_path: Path) -> set[tuple[str, str]]:
    """(module path, function) of the `[project.scripts]` of the nearest pyproject.toml,
    searched up to the repository root."""
    for directory in (target_path, *target_path.parents):
        pyproject = directory / "pyproject.toml"
        if pyproject.is_file():
            return _scripts(pyproject)
        if (directory / ".git").exists():
            break
    return set()


def _scripts(pyproject: Path) -> set[tuple[str, str]]:
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return set()
    project = data.get("project")
    scripts = project.get("scripts") if isinstance(project, dict) else None
    if not isinstance(scripts, dict):
        return set()
    return {
        (module.replace(".", "/"), function)
        for module, _, function in (str(v).partition(":") for v in scripts.values())
    }


def _is_entry_point(file: str, name: str, entry_points: set[tuple[str, str]]) -> bool:
    module_path = file.removesuffix(".py")
    return any(
        name == function and (module_path == module or module_path.endswith(f"/{module}"))
        for module, function in entry_points
    )


def _parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8-sig", errors="ignore"))
    except OSError, SyntaxError, ValueError, RecursionError:
        return None
