"""API route groups a repository declares, and those its integration tests reach (3.2).

A route group is the first meaningful segment of a route path (`/api/v1/caches/{id}` gives
`caches`). Declarations are read per framework: FastAPI routers and decorators (from the
syntax tree), NestJS controllers, Fastify/Express registrations and route calls, Laravel
route files. A test reaches a group when one of its paths holds the group as a segment, at
any position: a router mounted elsewhere (`include_router(prefix=...)`, `app.use`, a Laravel
prefix group) declares `/me`, and a test calling `/users/me` still reaches it.

shortcut: one test reaching `/auth` covers the whole group, paths built from variables only are
not seen, and groups are pooled across a repository's subprojects; refine to route level or
per-subproject if group coverage proves too coarse.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

_PY_ROUTE_METHODS = frozenset({"get", "post", "put", "patch", "delete", "api_route", "websocket"})
_SKIPPED_SEGMENT = re.compile(r"^(?:api|v\d+)$")
_SEGMENT = re.compile(r"^[\w\-]+$")
_COMMENTS = re.compile(r"/\*[\s\S]*?\*/|^\s*(?://|#).*$", re.MULTILINE)
# Module paths in imports would otherwise read as visited routes (`../routes/users`).
_IMPORTS = re.compile(r"^\s*(?:import|export)\b.*$|\brequire\([^)]*\)", re.MULTILINE)
_PATH_SEGMENT = re.compile(r"/([A-Za-z][\w\-]*)")
_JS_PREFIXES = re.compile(r"""register\([^)]*prefix:\s*['"`]([^'"`]*)""")
_JS_CONTROLLER = re.compile(r"""@Controller\(\s*['"`]([^'"`]*)""")
_JS_ROUTE = re.compile(
    r"""\b(?:app|router|fastify|server)\.(?:get|post|put|patch|delete|route)\(\s*['"`](/[^'"`]*)"""
)
_PHP_ROUTE = re.compile(
    r"""Route::(?:get|post|put|patch|delete|apiResource|resource|prefix)\(\s*['"]([^'"]*)"""
)

type PrefixCache = dict[Path, str]


def route_group(path: str) -> str | None:
    """The group of a route path: its first segment that is not `api`, a version, a file name
    or a wildcard. A path starting with a parameter (`/{id}`) has no group."""
    for segment in path.split("/"):
        if segment and segment[0] in "{:$<":
            return None
        if not _SEGMENT.match(segment) or _SKIPPED_SEGMENT.match(segment):
            continue
        return segment.lower()
    return None


def declared_groups(file_path: Path, source: str, prefixes: PrefixCache) -> set[str]:
    """Route groups a source file declares."""
    if file_path.suffix == ".py":
        paths = _python_paths(file_path, source, prefixes)
    elif file_path.suffix in {".js", ".ts"}:
        source = _COMMENTS.sub("", source)
        paths = [
            *_JS_PREFIXES.findall(source),
            *_JS_CONTROLLER.findall(source),
            *_JS_ROUTE.findall(source),
        ]
    elif file_path.suffix == ".php" and "routes" in file_path.parts:
        paths = _PHP_ROUTE.findall(_COMMENTS.sub("", source))
    else:
        return set()
    return {group for path in paths if (group := route_group(f"/{path}"))}


def reached_groups(source: str) -> set[str]:
    """Path segments a test file visits, lower-cased, imports left aside."""
    return {segment.lower() for segment in _PATH_SEGMENT.findall(_IMPORTS.sub("", source))}


def _python_paths(file_path: Path, source: str, prefixes: PrefixCache) -> list[str]:
    tree = _parse(source)
    if tree is None:
        return []
    prefix = _router_prefix(file_path, tree, prefixes)
    paths: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            paths.extend(
                path
                for decorator in node.decorator_list
                if (path := _route_path(decorator, prefix)) is not None
            )
    return paths


def _route_path(decorator: ast.expr, prefix: str) -> str | None:
    """The path a route decorator declares; `@app.<verb>` is never under a router prefix.
    None for anything else (`@mock.patch("module.attr")`, a route hidden from the schema)."""
    path = _decorator_path(decorator)
    if path is None or _is_hidden(decorator):
        return None
    func = decorator.func if isinstance(decorator, ast.Call) else None
    owner = func.value if isinstance(func, ast.Attribute) else None
    on_app = isinstance(owner, ast.Name) and owner.id == "app"
    return path if on_app else prefix + path


def _decorator_path(decorator: ast.expr) -> str | None:
    if not (
        isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr in _PY_ROUTE_METHODS
        and decorator.args
    ):
        return None
    first = decorator.args[0]
    if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
        return None
    return first.value if first.value == "" or first.value.startswith("/") else None


def _is_hidden(decorator: ast.expr) -> bool:
    return isinstance(decorator, ast.Call) and any(
        k.arg == "include_in_schema"
        and isinstance(k.value, ast.Constant)
        and k.value.value is False
        for k in decorator.keywords
    )


def _router_prefix(file_path: Path, tree: ast.Module, prefixes: PrefixCache) -> str:
    """The `APIRouter(prefix=...)` of a module; a module importing `router` from a sibling
    (`from .caches import router`) shares that sibling's prefix."""
    if file_path not in prefixes:
        prefixes[file_path] = ""  # guards against import cycles
        prefixes[file_path] = _own_prefix(tree) or _sibling_prefix(file_path, tree, prefixes)
    return prefixes[file_path]


def _own_prefix(tree: ast.Module) -> str:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("APIRouter"):
            for keyword in node.keywords:
                if keyword.arg == "prefix" and isinstance(keyword.value, ast.Constant):
                    return str(keyword.value.value)
    return ""


def _sibling_prefix(file_path: Path, tree: ast.Module, prefixes: PrefixCache) -> str:
    for node in tree.body:
        if not (isinstance(node, ast.ImportFrom) and node.level == 1 and node.module):
            continue
        if not any(alias.name == "router" for alias in node.names):
            continue
        sibling = file_path.parent / f"{node.module.replace('.', '/')}.py"
        sibling_tree = _parse(_read(sibling)) if sibling.is_file() else None
        if sibling_tree is not None:
            return _router_prefix(sibling, sibling_tree, prefixes)
    return ""


def _parse(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError, ValueError:
        return None


def _read(file_path: Path) -> str:
    try:
        return file_path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return ""
