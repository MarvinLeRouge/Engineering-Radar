"""FastAPI routes and the access control that applies to them (4.6a).

Protection is followed from the route to where it is declared: its own dependencies, an
`Annotated` alias, a dependency that itself needs a user, a check called by the handler, the
router (own, imported or including one) and an authentication middleware on the application.

shortcut: routers included from a loop or built by a function call are not linked to their
parent, so protection given only at that point is missed; resolve them if it shows up.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from radar_audit.runners.route_auth_common import (
    is_access_name,
    is_checking_call,
    route_entry,
)

_METHODS = frozenset({"get", "post", "put", "patch", "delete", "websocket"})
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_ROUTER_CLASSES = frozenset({"APIRouter", "FastAPI"})

type RouterKey = tuple[Path, str]
type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass
class _Edge:
    parent: RouterKey | None
    prefix: str
    protected: bool


@dataclass
class _Router:
    prefix: str
    protected: bool
    edges: list[_Edge] = field(default_factory=list)


class FastApiRoutes:
    """Routes declared by a repository's Python files, read together to follow imports."""

    def __init__(self, sources: dict[Path, str]) -> None:
        """Parse the files that mention FastAPI concepts or may be imported by them."""
        self._trees = {path: tree for path, text in sources.items() if (tree := _parse(text))}
        self._nodes = {path: list(ast.walk(tree)) for path, tree in self._trees.items()}
        self._by_stem: dict[str, list[Path]] = {}
        for path in self._trees:
            stem = path.parent.name if path.name == "__init__.py" else path.stem
            self._by_stem.setdefault(stem, []).append(path)
        self._imports = {path: self._read_imports(path) for path in self._trees}
        self._access_names: set[str] = set()
        self._collect_access_names()
        self._routers: dict[RouterKey, _Router] = {}
        for path in self._trees:
            self._collect_routers(path)
        for path in self._trees:
            self._link_routers(path)

    def routes(self, target_path: Path) -> Iterator[dict[str, object]]:
        """Every route, with the status of its access control."""
        for path, nodes in self._nodes.items():
            file = str(path.relative_to(target_path))
            for node in nodes:
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if (declared := _declared_route(decorator)) is None:
                        continue
                    method, route_path, owner, dependencies = declared
                    prefix, protected = self._effective(self._resolve(path, owner), frozenset())
                    yield route_entry(
                        "fastapi",
                        method,
                        prefix + route_path or "/",
                        (file, decorator.lineno),
                        protected=protected
                        or self._checks_access(node.args)
                        or self._checks_access(dependencies)
                        or _checks_in_body(node),
                    )

    # Access control

    def _checks_access(self, node: ast.AST | None) -> bool:
        """Tell whether a signature or a `dependencies=` value holds an access check."""
        if node is None:
            return False
        names = {_last_name(n) for n in ast.walk(node) if isinstance(n, (ast.Name, ast.Attribute))}
        return bool(names & self._access_names) or any(
            _is_access_dependency(n) for n in ast.walk(node)
        )

    def _collect_access_names(self) -> None:
        """Aliases and dependencies that need an access check, followed until none is added."""
        candidates = [c for nodes in self._nodes.values() for n in nodes for c in _candidates(n)]
        while True:
            found = {
                name
                for name, node in candidates
                if name not in self._access_names and self._checks_access(node)
            }
            if not found:
                return
            self._access_names |= found

    # Routers

    def _collect_routers(self, path: Path) -> None:
        for node in self._nodes[path]:
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            value = node.value
            if not (isinstance(value, ast.Call) and _last_name(value.func) in _ROUTER_CLASSES):
                continue
            router = _Router(
                _constant(_keyword(value, "prefix")),
                self._checks_access(_keyword(value, "dependencies")),
            )
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    self._routers[path, target.id] = router

    def _link_routers(self, path: Path) -> None:
        for node in self._nodes[path]:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._link_function_middleware(path, node)
            if not (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args
            ):
                continue
            owner = self._resolve(path, node.func.value)
            if node.func.attr == "include_router":
                child = self._resolve(path, node.args[0])
                if child is not None:
                    self._routers[child].edges.append(
                        _Edge(
                            owner,
                            _constant(_keyword(node, "prefix")),
                            self._checks_access(_keyword(node, "dependencies")),
                        )
                    )
            elif node.func.attr == "add_middleware":
                self._protect(owner, _last_name(node.args[0]))

    def _link_function_middleware(self, path: Path, node: FunctionNode) -> None:
        for decorator in node.decorator_list:
            func = decorator.func if isinstance(decorator, ast.Call) else None
            if isinstance(func, ast.Attribute) and func.attr == "middleware":
                self._protect(self._resolve(path, func.value), node.name)

    def _protect(self, owner: RouterKey | None, middleware: str) -> None:
        if owner is not None and is_access_name(middleware):
            self._routers[owner].protected = True

    def _effective(self, key: RouterKey | None, seen: frozenset[RouterKey]) -> tuple[str, bool]:
        """Full prefix of a router, and whether every way to reach it is protected."""
        if key is None or key in seen:
            return "", False
        router = self._routers[key]
        if not router.edges:
            return router.prefix, router.protected
        parents = [(e, *self._effective(e.parent, seen | {key})) for e in router.edges]
        edge, parent_prefix, _ = parents[0]
        protected = all(e.protected or parent_protected for e, _, parent_protected in parents)
        return parent_prefix + edge.prefix + router.prefix, router.protected or protected

    # Imports

    def _resolve(self, path: Path, node: ast.AST) -> RouterKey | None:
        """The router a name (`router`) or an attribute (`findings.router`) stands for."""
        if isinstance(node, ast.Name):
            return self._resolve_name(path, node.id, frozenset())
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            module = self._imports[path].get(node.value.id)
            if module is not None and module[1] is None:
                return self._resolve_name(module[0], node.attr, frozenset())
        return None

    def _resolve_name(self, path: Path, name: str, seen: frozenset[Path]) -> RouterKey | None:
        if (path, name) in self._routers:
            return path, name
        imported = self._imports[path].get(name)
        if imported is None or imported[1] is None or path in seen:
            return None
        return self._resolve_name(imported[0], imported[1], seen | {path})

    def _read_imports(self, path: Path) -> dict[str, tuple[Path, str | None]]:
        """Local name -> (file, attribute), the attribute being None for a whole module."""
        imports: dict[str, tuple[Path, str | None]] = {}
        for node in self._nodes[path]:
            if not isinstance(node, ast.ImportFrom):
                continue
            for alias in node.names:
                parts = (node.module or "").split(".") if node.module else []
                submodule = self._find_module(path, node.level, [*parts, alias.name])
                if submodule is not None:
                    imports[alias.asname or alias.name] = (submodule, None)
                elif module := self._find_module(path, node.level, parts):
                    imports[alias.asname or alias.name] = (module, alias.name)
        return imports

    def _find_module(self, path: Path, level: int, parts: list[str]) -> Path | None:
        if level:
            base = path.parents[level - 1].joinpath(*parts)
            options = (base.with_suffix(".py"), base / "__init__.py")
            return next((option for option in options if option in self._trees), None)
        if not parts:
            return None
        for candidate in self._by_stem.get(parts[-1], []):
            module = candidate.parent if candidate.name == "__init__.py" else candidate
            if module.with_suffix("").parts[-len(parts) :] == tuple(parts):
                return candidate
        return None


def _candidates(node: ast.AST) -> Iterator[tuple[str, ast.AST]]:
    """Names that may stand for an access check: functions, and `Annotated` aliases."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        yield node.name, node.args
    elif isinstance(node, ast.TypeAlias):
        yield node.name.id, node.value
    elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript):
        for target in node.targets:
            if isinstance(target, ast.Name):
                yield target.id, node.value


def _is_access_dependency(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    name = _last_name(node.func)
    if name == "Security":
        return True
    return name == "Depends" and bool(node.args) and is_access_name(_last_name(node.args[0]))


def _checks_in_body(function: FunctionNode) -> bool:
    return any(
        isinstance(node, ast.Call) and is_checking_call(_last_name(node.func))
        for statement in function.body
        for node in ast.walk(statement)
    )


def _declared_route(
    decorator: ast.expr,
) -> tuple[str, str, ast.expr, ast.expr | None] | None:
    """Method, path, router and `dependencies=` of a route decorator, None for any other."""
    if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)):
        return None
    name = decorator.func.attr
    if name not in _METHODS and name != "api_route":
        return None
    path = _route_path(decorator)
    if path is None:
        return None
    method = name.upper() if name != "api_route" else _api_route_method(decorator)
    return method, path, decorator.func.value, _keyword(decorator, "dependencies")


def _route_path(decorator: ast.Call) -> str | None:
    """The literal path of a route; None for `@mock.patch("module.attr")` and computed paths."""
    node = decorator.args[0] if decorator.args else _keyword(decorator, "path")
    if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
        return None
    return node.value if node.value == "" or node.value.startswith("/") else None


def _api_route_method(decorator: ast.Call) -> str:
    methods = _keyword(decorator, "methods")
    names = {_constant(n).upper() for n in ast.walk(methods)} if methods else set()
    return "ANY" if names & _WRITE_METHODS else "GET"


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _constant(node: ast.AST | None) -> str:
    value = node.value if isinstance(node, ast.Constant) else None
    return value if isinstance(value, str) else ""


def _last_name(node: ast.AST) -> str:
    if isinstance(node, ast.Call):
        return _last_name(node.func)
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _parse(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError, ValueError:
        return None
