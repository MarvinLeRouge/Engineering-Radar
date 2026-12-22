"""Signals telling that a test file reaches a real dependency (criterion 3.2).

A test file counts as an integration test when it reaches a real database, or calls the
application through an HTTP client without mocking its services. Python is read from its
syntax tree (calls and imports, never strings or comments), and pytest fixtures are resolved
through the `conftest.py` files above the test, so a test using a fixture that builds a
migrated database is classified by what the fixture does, not by its name.

shortcut: fixtures defined in classes, imported from helper modules or `pytest_plugins` are
not followed; upgrade if a repo's integration tests are missed for that reason.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

REAL_DATABASE = "real-database"
HTTP_CLIENT = "http-client"

_PY_DB_CALLS = (
    "create_engine",
    "create_async_engine",
    "metadata.create_all",
    "command.upgrade",
    "MongoClient",
    "AsyncMongoClient",
    "AsyncIOMotorClient",
)
_PY_HTTP_CALLS = ("TestClient", "ASGITransport")
_FIXTURE_DECORATORS = frozenset({"pytest.fixture", "fixture", "pytest_asyncio.fixture"})

_JS_DB = re.compile(r"new PrismaClient\(|mongoose\.connect\(|\bknex\(|\bdrizzle\(|testcontainers")
# Generic constructor names count only beside the driver they come from.
_JS_GATED_DB = (
    (re.compile(r"new Pool\("), re.compile(r"""['"]pg['"]""")),
    (re.compile(r"new DataSource\("), re.compile(r"""['"]typeorm['"]""")),
)
_JS_HTTP = re.compile(
    r"""from\s+['"]supertest['"]|require\(\s*['"]supertest['"]"""
    r"|\b(?:app|server|fastify|instance)\.inject\("
)
# Mocking a third-party module (Sentry, a mailer) keeps the app real; mocking own code does not.
_JS_MOCK = re.compile(r"""\b(?:vi|jest)\.mock\(\s*['"]\.|\boverrideProvider\(""")
_PHP_DB = re.compile(
    r"\b(?:Lazily)?RefreshDatabase\b|\bDatabase(?:Transactions|Migrations|Truncation)\b"
)
_PHP_HTTP = re.compile(r"\$this(?:->\w+\([^;]*?\))*->(?:get|post|put|patch|delete|json)(?:Json)?\(")


@dataclass(frozen=True)
class _Facts:
    db: bool
    http: bool
    mocks: bool


@dataclass(frozen=True)
class _Fixture:
    params: frozenset[str]
    facts: _Facts
    autouse: bool


type FixtureCache = dict[Path, dict[str, _Fixture]]


def js_signal(source: str) -> str | None:
    """The real dependency a JS/TS test file reaches, if any."""
    gated = any(call.search(source) and lib.search(source) for call, lib in _JS_GATED_DB)
    if _JS_DB.search(source) or gated:
        return REAL_DATABASE
    if _JS_HTTP.search(source) and not _JS_MOCK.search(source):
        return HTTP_CLIENT
    return None


def php_signal(source: str) -> str | None:
    """The real dependency a PHP test file reaches, if any."""
    if _PHP_DB.search(source):
        return REAL_DATABASE
    if _PHP_HTTP.search(source):
        return HTTP_CLIENT
    return None


def python_signal(
    file_path: Path, source: str, target_path: Path, cache: FixtureCache
) -> str | None:
    """The real dependency a Python test file reaches, directly or through its fixtures."""
    tree = _parse(source)
    if tree is None:
        return None
    fixtures = _visible_fixtures(file_path, target_path, cache)
    _layer(fixtures, _module_fixtures(tree))
    used = [fixtures[name].facts for name in _closure(_used_names(tree, fixtures), fixtures)]
    reached = _combine([_facts(tree), *used])
    if reached.db:
        return REAL_DATABASE
    if reached.http and not reached.mocks:
        return HTTP_CLIENT
    return None


def _combine(facts: list[_Facts]) -> _Facts:
    return _Facts(
        db=any(f.db for f in facts),
        http=any(f.http for f in facts),
        mocks=any(f.mocks for f in facts),
    )


def _visible_fixtures(
    file_path: Path, target_path: Path, cache: FixtureCache
) -> dict[str, _Fixture]:
    """Fixtures of the conftest.py files from the repository root down to the test's folder;
    a nearer conftest overrides a farther one, as in pytest."""
    directories = [file_path.parent]
    while directories[-1] != target_path and target_path in directories[-1].parents:
        directories.append(directories[-1].parent)
    fixtures: dict[str, _Fixture] = {}
    for directory in reversed(directories):
        conftest = directory / "conftest.py"
        if conftest not in cache:
            tree = _parse(_read(conftest)) if conftest.is_file() else None
            cache[conftest] = _module_fixtures(tree) if tree else {}
        _layer(fixtures, cache[conftest])
    return fixtures


def _layer(fixtures: dict[str, _Fixture], nearer: dict[str, _Fixture]) -> None:
    """Apply `nearer` fixtures over `fixtures`. An override requesting its own name
    (`def db(db): ...`) extends the farther fixture, so it keeps what that one reaches."""
    for name, fixture in nearer.items():
        farther = fixtures.get(name)
        if farther is not None and name in fixture.params:
            fixture = _Fixture(
                params=(fixture.params - {name}) | farther.params,
                facts=_combine([fixture.facts, farther.facts]),
                autouse=fixture.autouse or farther.autouse,
            )
        fixtures[name] = fixture


def _module_fixtures(tree: ast.Module) -> dict[str, _Fixture]:
    functions = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    db_helpers = {f.name for f in functions if _fixture_decorator(f) is None and _facts(f).db}
    fixtures = {}
    for function in functions:
        decorator = _fixture_decorator(function)
        if decorator is None:
            continue
        facts = _facts(function)
        # A fixture calling a helper of its module that builds the database counts as one.
        if not facts.db and _called_names(function) & db_helpers:
            facts = _Facts(db=True, http=facts.http, mocks=facts.mocks)
        fixtures[_fixture_name(function, decorator)] = _Fixture(
            params=frozenset(_arg_names(function)), facts=facts, autouse=_is_autouse(decorator)
        )
    return fixtures


def _facts(node: ast.AST) -> _Facts:
    calls = [ast.unparse(n.func) for n in ast.walk(node) if isinstance(n, ast.Call)]
    imports = _imported_modules(node)
    return _Facts(
        db=any(_is_call_to(c, _PY_DB_CALLS) for c in calls)
        or any(m.split(".")[0] == "testcontainers" for m in imports),
        http=any(_is_call_to(c, _PY_HTTP_CALLS) for c in calls),
        mocks="unittest.mock" in imports or _uses_mocking_names(node),
    )


def _uses_mocking_names(node: ast.AST) -> bool:
    return any(
        (isinstance(n, ast.Name) and n.id == "mocker")
        or (isinstance(n, ast.arg) and n.arg == "mocker")
        or (isinstance(n, ast.Attribute) and n.attr == "dependency_overrides")
        for n in ast.walk(node)
    )


def _imported_modules(node: ast.AST) -> set[str]:
    """Dotted names a node imports; `from unittest import mock` gives `unittest.mock`."""
    modules: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Import):
            modules.update(alias.name for alias in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            modules.add(n.module)
            modules.update(f"{n.module}.{alias.name}" for alias in n.names)
    return modules


def _is_call_to(call: str, names: tuple[str, ...]) -> bool:
    return any(call == name or call.endswith(f".{name}") for name in names)


def _called_names(node: ast.AST) -> set[str]:
    return {
        n.func.id
        for n in ast.walk(node)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }


def _used_names(tree: ast.Module, fixtures: dict[str, _Fixture]) -> set[str]:
    """Fixtures the module requests: test arguments, `usefixtures` (decorator or
    `pytestmark`), `request.getfixturevalue(...)`, plus every autouse fixture."""
    used = {name for name, fixture in fixtures.items() if fixture.autouse}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test"
        ):
            used.update(_arg_names(node))
        elif isinstance(node, ast.Call):
            used.update(_requested_by_call(node))
    return used & fixtures.keys()


def _requested_by_call(call: ast.Call) -> set[str]:
    function = ast.unparse(call.func)
    if function == "pytest.mark.usefixtures":
        arguments = call.args
    elif function.endswith(".getfixturevalue"):
        arguments = call.args[:1]
    else:
        return set()
    return {a.value for a in arguments if isinstance(a, ast.Constant) and isinstance(a.value, str)}


def _closure(names: set[str], fixtures: dict[str, _Fixture]) -> set[str]:
    """`names` plus every fixture they request, directly or through other fixtures."""
    pending, seen = list(names), set(names)
    while pending:
        for param in fixtures[pending.pop()].params & fixtures.keys():
            if param not in seen:
                seen.add(param)
                pending.append(param)
    return seen


def _arg_names(function: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    return [a.arg for a in (*function.args.args, *function.args.kwonlyargs)]


def _fixture_decorator(function: ast.FunctionDef | ast.AsyncFunctionDef) -> ast.expr | None:
    for decorator in function.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if ast.unparse(target) in _FIXTURE_DECORATORS:
            return decorator
    return None


def _fixture_name(function: ast.FunctionDef | ast.AsyncFunctionDef, decorator: ast.expr) -> str:
    """The name tests request: `@pytest.fixture(name="db")` renames the function."""
    if isinstance(decorator, ast.Call):
        for keyword in decorator.keywords:
            if keyword.arg == "name" and isinstance(keyword.value, ast.Constant):
                return str(keyword.value.value)
    return function.name


def _is_autouse(decorator: ast.expr) -> bool:
    return isinstance(decorator, ast.Call) and any(
        k.arg == "autouse" and isinstance(k.value, ast.Constant) and k.value.value is True
        for k in decorator.keywords
    )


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
