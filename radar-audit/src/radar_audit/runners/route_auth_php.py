"""Laravel routes and the access control that applies to them (4.6a).

shortcut: only the route files are read. Middleware set in a controller, in
`bootstrap/app.php` or by `Gate` calls is missed; follow them if it shows up.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from radar_audit.runners.route_auth_common import (
    closing_index,
    first_string,
    is_access_name,
    join_path,
    line_of,
    route_entry,
    split_arguments,
)

_ROUTE = re.compile(r"\bRoute::(\w+)\s*(?=\()")
_CHAINED = re.compile(r"\s*->\s*(\w+)\s*(?=\()")
_METHODS = {
    "get": "GET",
    "view": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "any": "ANY",
    "match": "ANY",
    "resource": "RESOURCE",
    "apiResource": "RESOURCE",
}
_MIDDLEWARE_NAME = re.compile(r"[\w.]+(?::\w+)?")
_ACCESS_MIDDLEWARE = re.compile(r"^(?:can:\w+|signed|verified|password\.confirm)$")
_GROUP_MIDDLEWARE = re.compile(r"""['"]middleware['"]\s*=>\s*(\[[^\]]*\]|['"][^'"]*['"])""")
_GROUP_PREFIX = re.compile(r"""['"]prefix['"]\s*=>\s*['"]([^'"]*)""")

type Call = tuple[str, int, int]


def laravel_routes(
    source: str,
    file: str,
    span: tuple[int, int] | None = None,
    prefix: str = "",
    *,
    protected: bool = False,
) -> Iterator[dict[str, object]]:
    """Routes declared in a route file, or in the part of it a group holds (`span`)."""
    position, end = span or (0, len(source))
    while match := _ROUTE.search(source, position, end):
        calls = _call_chain(source, match)
        position = calls[-1][2] + 1
        arguments = [(name, source[start + 1 : stop]) for name, start, stop in calls]
        call_prefix = join_path(prefix, *(_group_prefix(*call) for call in arguments))
        call_protected = protected or any(_sets_access(*call) for call in arguments)
        if calls[-1][0] == "group":
            body = _closure_body(source, calls[-1])
            yield from laravel_routes(source, file, body, call_prefix, protected=call_protected)
        elif verb := _verb_call(arguments):
            yield route_entry(
                "laravel",
                _METHODS[verb[0]],
                join_path(call_prefix, _route_path(*verb)),
                (file, line_of(source, match.start())),
                protected=call_protected,
            )


def _verb_call(calls: list[tuple[str, str]]) -> tuple[str, str] | None:
    """The call declaring the route, which may follow others: `middleware('auth')->get(...)`."""
    return next((call for call in calls if call[0] in _METHODS), None)


def _route_path(name: str, arguments: str) -> str:
    """The path of a route call; `match` takes its methods first."""
    parts = split_arguments(arguments)
    return first_string(parts[1] if name == "match" and len(parts) > 1 else arguments)


def _call_chain(source: str, match: re.Match[str]) -> list[Call]:
    """`Route::a(...)->b(...)` as (name, opening index, closing index) calls."""
    calls = [(match.group(1), match.end(), closing_index(source, match.end()))]
    while chained := _CHAINED.match(source, calls[-1][2] + 1):
        calls.append((chained.group(1), chained.end(), closing_index(source, chained.end())))
    return calls


def _closure_body(source: str, group: Call) -> tuple[int, int]:
    _, start, stop = group
    opening = source.find("{", start, stop)
    return (opening + 1, closing_index(source, opening)) if opening >= 0 else (stop, stop)


def _sets_access(name: str, arguments: str) -> bool:
    if name == "group":
        found = _GROUP_MIDDLEWARE.search(arguments.split("function", 1)[0])
        arguments = found.group(1) if found else ""
    elif name != "middleware":
        return False
    return any(
        is_access_name(middleware) or _ACCESS_MIDDLEWARE.match(middleware)
        for middleware in _MIDDLEWARE_NAME.findall(arguments)
    )


def _group_prefix(name: str, arguments: str) -> str:
    if name == "prefix":
        return first_string(arguments)
    found = _GROUP_PREFIX.search(arguments.split("function", 1)[0]) if name == "group" else None
    return found.group(1) if found else ""
