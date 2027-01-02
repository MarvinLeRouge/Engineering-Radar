"""NestJS, Fastify and Express routes and the access control that applies to them (4.6a).

shortcut: read with patterns, not a parser. Protection given where an Express router is
mounted (`app.use('/x', requireAuth, router)`) is not followed; add it with a real case.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from radar_audit.runners.route_auth_common import (
    closing_index,
    first_string,
    is_access_name,
    join_path,
    line_of,
    mentions_access,
    route_entry,
    split_arguments,
)

_DECORATOR = re.compile(r"@(\w+)\s*(?=\()")
_NEST_METHODS = frozenset({"Get", "Post", "Put", "Patch", "Delete", "All"})
_NEST_PUBLIC = frozenset({"Public", "IsPublic", "SkipAuth", "AllowAnonymous"})
_APP_GUARD = re.compile(r"\bAPP_GUARD\s*,\s*use(?:Class|Existing)\s*:\s*(\w+)")
_GLOBAL_GUARDS = re.compile(r"\.useGlobalGuards\s*(?=\()")

_GENERIC = r"\s*(?:<[^()]*?>)?\s*(?=\()"
_ROUTE_CALL = re.compile(rf"(\w+)\.(get|post|put|patch|delete|all){_GENERIC}")
_ROUTE_OBJECT = re.compile(rf"\.route{_GENERIC}")
_REGISTER = re.compile(r"\.register\s*(?=\()")
_FILE_HOOK = re.compile(r"\.(addHook|use)\s*(?=\()")
_HTTP_CLIENTS = frozenset({"axios", "http", "https", "client", "request", "got"})
_ACCESS_HOOKS = ("onRequest", "preParsing", "preValidation", "preHandler")
_PREFIX = re.compile(r"""\bprefix\s*:\s*['"`]([^'"`]*)""")
_URL = re.compile(r"""\b(?:url|path)\s*:\s*['"`]([^'"`]*)""")
_METHOD = re.compile(r"\bmethod\s*:\s*(\[[^\]]*\]|['\"]\w+['\"])")
_DEFINITION = re.compile(r"\b(?:function|const)\s+(\w+)")
_READ_METHODS = frozenset({"GET", "HEAD"})


@dataclass(frozen=True)
class Registration:
    """Where a Fastify plugin is registered: its prefix, and the hooks that apply to it."""

    prefix: str
    protected: bool


def has_global_guard(source: str) -> bool:
    """Tell whether a NestJS file registers an access guard for the whole application."""
    return any(is_access_name(name) for name in _APP_GUARD.findall(source)) or any(
        mentions_access(_arguments(source, match)) for match in _GLOBAL_GUARDS.finditer(source)
    )


def nest_routes(source: str, file: str, *, global_guard: bool) -> Iterator[dict[str, object]]:
    """Routes of NestJS controllers."""
    prefix, class_guarded = "", False
    for block in _decorator_blocks(source):
        names = {name: arguments for name, arguments, _ in block}
        guarded = mentions_access(names.get("UseGuards", ""))
        if "Controller" in names:
            prefix, class_guarded = first_string(names["Controller"]), guarded
            continue
        for name, arguments, index in block:
            if name in _NEST_METHODS:
                yield route_entry(
                    "nestjs",
                    "ANY" if name == "All" else name.upper(),
                    join_path(prefix, first_string(arguments)),
                    (file, line_of(source, index)),
                    protected=guarded or class_guarded or global_guard,
                    public=bool(_NEST_PUBLIC & names.keys()),
                )


def _decorator_blocks(source: str) -> Iterator[list[tuple[str, str, int]]]:
    """Consecutive decorators, which all apply to the same class, method or parameter."""
    block: list[tuple[str, str, int]] = []
    end = 0
    for match in _DECORATOR.finditer(source):
        if match.start() < end:
            continue  # inside the arguments of the previous decorator
        if block and source[end : match.start()].strip():
            yield block
            block = []
        end = closing_index(source, match.end()) + 1
        block.append((match.group(1), source[match.end() + 1 : end - 1], match.start()))
    if block:
        yield block


def registrations(source: str) -> dict[str, Registration]:
    """Fastify plugins registered by a file, by name."""
    protected = _has_file_hook(source)
    found: dict[str, Registration] = {}
    for match in _REGISTER.finditer(source):
        arguments = split_arguments(_arguments(source, match))
        prefix = _PREFIX.search(arguments[1]) if len(arguments) > 1 else None
        if arguments:
            found[arguments[0]] = Registration(prefix.group(1) if prefix else "", protected)
    return found


def server_routes(
    source: str, file: str, registered: dict[str, Registration]
) -> Iterator[dict[str, object]]:
    """Routes of Fastify and Express applications, routers and plugins."""
    registration = next(
        (registered[name] for name in _DEFINITION.findall(source) if name in registered),
        Registration("", False),
    )
    file_protected = registration.protected or _has_file_hook(source)
    for method, path, protected, index in [*_call_routes(source), *_object_routes(source)]:
        yield route_entry(
            "node",
            method,
            registration.prefix + path,
            (file, line_of(source, index)),
            protected=protected or file_protected,
        )


def _call_routes(source: str) -> Iterator[tuple[str, str, bool, int]]:
    """`app.get('/path', { preHandler }, handler)` and `router.get('/path', check, handler)`."""
    for match in _ROUTE_CALL.finditer(source):
        arguments = split_arguments(_arguments(source, match))
        if match.group(1) in _HTTP_CLIENTS or len(arguments) < 2:
            continue
        path = first_string(arguments[0])
        if arguments[0][0] not in "'\"`" or not path.startswith("/"):
            continue
        # The last argument is the handler, unless Fastify's options hold it.
        checks = arguments[1:] if arguments[-1].startswith("{") else arguments[1:-1]
        method = "ANY" if match.group(2) == "all" else match.group(2).upper()
        yield method, path, any(_is_check(check) for check in checks), match.start()


def _object_routes(source: str) -> Iterator[tuple[str, str, bool, int]]:
    """`app.route({ method, url, preHandler, handler })`."""
    for match in _ROUTE_OBJECT.finditer(source):
        options = _arguments(source, match).strip()
        url, method = _URL.search(options), _METHOD.search(options)
        if options.startswith("{") and url and method:
            methods = {name.upper() for name in re.findall(r"\w+", method.group(1))}
            if methods <= _READ_METHODS:
                name = "GET"
            else:
                name = methods.pop() if len(methods) == 1 else "ANY"
            yield name, url.group(1), _is_check(options), match.start()


def _is_check(argument: str) -> bool:
    """Whether a route argument checks access: a middleware, or a hook of an options object."""
    if not argument.startswith("{"):
        return mentions_access(argument)
    return any(
        entry.startswith(_ACCESS_HOOKS) and mentions_access(entry)
        for entry in split_arguments(argument[1:-1])
    )


def _has_file_hook(source: str) -> bool:
    """Whether a file adds an access check to everything it declares."""
    for match in _FILE_HOOK.finditer(source):
        arguments = split_arguments(_arguments(source, match))
        if not arguments:
            continue
        if match.group(1) == "addHook":
            applies = first_string(arguments[0]) in _ACCESS_HOOKS
        else:
            applies = arguments[0][0] not in "'\"`"  # `use('/path', ...)` covers a part only
        if applies and mentions_access(" ".join(arguments)):
            return True
    return False


def _arguments(source: str, match: re.Match[str]) -> str:
    return source[match.end() + 1 : closing_index(source, match.end())]
