"""What counts as access control, and as a public route, whatever the framework (4.6a)."""

from __future__ import annotations

import re
from collections.abc import Iterator

# `require_current_user`, `JwtAuthGuard` and `auth:sanctum` split into lower-case words.
_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
_IDENTIFIER = re.compile(r"[A-Za-z_][\w:]*")
_ACCESS_WORDS = frozenset(
    "auth oauth authn authz authenticate authenticated authentication authorize authorized "
    "authorization jwt bearer admin token credentials permission permissions role roles "
    "scopes".split()
)
# Too common alone (`get_user`, `owner_id`): they need a checking word next to them.
_CHECKED_WORDS = frozenset("user owner member key login caller access signature".split())
_CHECKING_WORDS = frozenset(
    "require requires required current check verify validate ensure active".split()
)
# In a handler's body, `issue_token()` checks nothing: the call must say that it checks.
_CHECKING_CALL_WORDS = frozenset("require check verify validate ensure consume".split())
# `AuthService` or `authRouter` gives access to something, it does not check the caller.
_OTHER_PURPOSE_WORDS = frozenset(
    "repository service client settings config factory router routes controller throttle "
    "throttler limiter csrf xsrf".split()
)

_PUBLIC_NAMES = frozenset(
    "login signin sign-in register signup sign-up verify-email resend-verification "
    "forgot-password reset-password health healthz ready readyz live livez ping version docs "
    "redoc openapi.json".split()
)
# Public only at the root or under an auth path: `/caches/refresh` is a normal route.
_AUTH_FLOW_NAMES = frozenset({"refresh", "token", "logout", "callback", "verify"})
_AUTH_PARENTS = frozenset({"auth", "oauth", "oauth2"})
_VERSION_SEGMENT = re.compile(r"^(?:api|v\d+)$")
_STATIC_FILE = re.compile(r"^[\w\-.]+\.(?:js|css|html|ico|png|svg|txt|xml|map|webmanifest)$")
_CATCH_ALL = re.compile(r"^(?:\*|\{(?:any|path|full_path)(?::path)?\}|:(?:any|path)\*?)$")

_STRING = r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`"""
_COMMENT = r"//[^\n]*|/\*[\s\S]*?\*/"
_JS_TOKENS = re.compile(rf"({_STRING})|{_COMMENT}")
_PHP_TOKENS = re.compile(rf"({_STRING})|{_COMMENT}|#(?!\[)[^\n]*")
_BRACKETS = re.compile(rf"{_STRING}|[()\[\]{{}},]")
_FIRST_STRING = re.compile(r"""['"`]([^'"`]*)['"`]""")


def is_access_name(name: str) -> bool:
    """Tell whether a dependency, guard or middleware name reads as an access check.

    shortcut: a name is all we have, so a check with a neutral name is missed (the finding
    can be dismissed) and a check that does nothing is trusted.
    """
    words = {word.lower() for word in _WORD.findall(name)}
    if words & _OTHER_PURPOSE_WORDS:
        return False
    return bool(
        words & _ACCESS_WORDS
        or {"api", "key"} <= words
        or (words & _CHECKED_WORDS and words & _CHECKING_WORDS)
    )


def is_checking_call(name: str) -> bool:
    """Tell whether a function called by a handler reads as checking its caller."""
    words = {word.lower() for word in _WORD.findall(name)}
    return bool(words & _CHECKING_CALL_WORDS) and is_access_name(name)


def mentions_access(code: str) -> bool:
    """Tell whether any identifier in a piece of code reads as an access check."""
    return any(is_access_name(name) for name in _IDENTIFIER.findall(code))


def is_public(method: str, path: str) -> bool:
    """Tell whether a route is expected to be open: sign-in, health, docs, home page, assets."""
    segments = [s.lower() for s in path.split("/") if s and not _VERSION_SEGMENT.match(s)]
    if method == "GET" and _is_page_or_asset(segments):
        return True
    if method not in {"GET", "POST"} or not segments:
        return False
    *parents, last = segments
    if last in _AUTH_FLOW_NAMES:
        return not parents or parents[-1] in _AUTH_PARENTS
    return last in _PUBLIC_NAMES


def _is_page_or_asset(segments: list[str]) -> bool:
    if not segments:
        return True
    return bool(
        _STATIC_FILE.match(segments[-1]) or (len(segments) == 1 and _CATCH_ALL.match(segments[0]))
    )


def route_entry(
    framework: str,
    method: str,
    path: str,
    location: tuple[str, int],
    *,
    protected: bool,
    public: bool = False,
) -> dict[str, object]:
    """One declared route, as stored in the tool result."""
    if public or (not protected and is_public(method, path)):
        status = "public"
    else:
        status = "protected" if protected else "unprotected"
    return {
        "framework": framework,
        "method": method,
        "path": path,
        "file": location[0],
        "line": location[1],
        "status": status,
    }


def blank_comments(source: str, *, php: bool = False) -> str:
    """Replace comments by blanks, keeping strings and every position unchanged."""
    return (_PHP_TOKENS if php else _JS_TOKENS).sub(
        lambda m: m.group() if m.group(1) else re.sub(r"[^\n]", " ", m.group()), source
    )


def closing_index(source: str, opening: int) -> int:
    """Index of the bracket closing the one at `opening`; end of source when unbalanced."""
    for index, depth in _bracket_depths(source, opening):
        if depth == 0:
            return index
    return len(source)


def split_arguments(code: str) -> list[str]:
    """Split the inside of a call, array or object on its top-level commas."""
    parts: list[str] = []
    start = 0
    for index, depth in _bracket_depths(code, 0):
        if depth == 0 and code[index] == ",":
            parts.append(code[start:index].strip())
            start = index + 1
    return [part for part in [*parts, code[start:].strip()] if part]


def _bracket_depths(source: str, start: int) -> Iterator[tuple[int, int]]:
    depth = 0
    for match in _BRACKETS.finditer(source, start):
        token = match.group()
        if token in "([{":
            depth += 1
        elif token in ")]}":
            depth -= 1
        elif token != ",":
            continue
        yield match.start(), depth


def first_string(code: str) -> str:
    """The first string literal of a piece of code, or an empty string."""
    match = _FIRST_STRING.search(code)
    return match.group(1) if match else ""


def join_path(*parts: str) -> str:
    """Join path parts with single slashes, with a leading one."""
    return "/" + "/".join(part.strip("/") for part in parts if part.strip("/"))


def line_of(source: str, index: int) -> int:
    """1-based line number of a position."""
    return source.count("\n", 0, index) + 1
