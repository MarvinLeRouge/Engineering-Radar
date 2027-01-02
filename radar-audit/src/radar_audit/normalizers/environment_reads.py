"""What a repository reads from its environment, and how (criteria 12.2 and 12.3).

The sources come from audited repositories: files have a size limit and every repetition in a
pattern a maximum length, so that a minified or hostile file cannot stall the audit.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from radar_audit.normalizers.shared import iter_source_files
from radar_audit.scope import is_test_path

_EXTENSIONS = frozenset(
    {".py", ".php", ".js", ".cjs", ".mjs", ".jsx", ".ts", ".cts", ".mts", ".tsx", ".vue"}
)
_MAX_BYTES = 500_000
# Seeding scripts are run by hand, not when the application starts.
_SEED_DIRNAMES = frozenset({"seeds", "seeders"})

# Values fixed when a frontend is built; Vite defines DEV, PROD, MODE, SSR and BASE_URL itself.
_BUILD_TIME_READS = re.compile(
    r"\bimport\.meta\.env\.(?!(?:DEV|PROD|MODE|SSR|BASE_URL)\b)\w"
    r"|\bprocess\.env\.(?:REACT_APP_|VUE_APP_|NEXT_PUBLIC_)"
)
_READS = re.compile(
    r"\bos\.environ\b|\benviron(?:\[|\.get\()|\bgetenv\("
    r"|\bprocess\.env\b(?!\.(?:REACT_APP_|VUE_APP_|NEXT_PUBLIC_|NODE_ENV\b))"
    r"|\bConfigModule\.forRoot\b|(?<![\w>$])env\(\s{0,20}['\"]|\bEnv::get|\$_ENV\b"
)
# A schema that checks every variable it declares when the application starts.
_SCHEMA = re.compile(
    r"\bclass\s+\w{1,100}\([^)]{0,300}\bBaseSettings\b"
    r"|\b(?:safeParse|parse|parseAsync|validate|cleanEnv)\("
    r"(?:\s{0,20}process\.env\s{0,20}[,)]|\s{0,20}\{[^}]{0,500}\bprocess\.env\b)"
    r"|\bConfigModule\.forRoot\([\s\S]{0,500}?\bvalidat(?:e|ionSchema)\b"
    r"|['\"]@fastify/env['\"]"
)

_STOP = r"\b(?:raise|throw|exit|abort)\b"
_READ = (
    r"(?:\b(?:os\.)?environ\.get\(|\b(?:os\.)?getenv\(|\bprocess\.env(?:\.|\[)|(?<![\w>$])env\()"
)
# A read that fails by itself, or a missing variable followed by a stop.
_DIRECT_CHECK = re.compile(
    r"(?<!\bdel )(?<!\bdel os\.)\b(?:os\.)?environ\[[^\]\n]{1,200}\](?!\s{0,20}=(?!=)|\s{1,20}if\b)"
    r"|\bEnv::getOrFail\(|\b[cC]onfig\w{0,50}\.getOrThrow\("
    r"|(?<![\w>$])env\([^)\n]{0,200}\)\s{0,20}\?\?\s{0,20}throw\b"
    rf"|(?:\bnot\s{{1,20}}|!|\bempty\()\(?(?:\w{{1,100}}\s{{0,5}}:=\s{{0,5}})?{_READ}"
    rf"[\s\S]{{0,300}}?{_STOP}"
    rf"|\bnot\s{{1,20}}in\s{{1,20}}(?:os\.)?environ\b[\s\S]{{0,300}}?{_STOP}"
)
_ANY_READ = re.compile(_READ)
_ASSIGNED_TO = re.compile(r"(\w{1,100})\s{0,20}(?::[^=;\n]{0,100})?=\s{0,20}[^=;\n]{0,100}$")
_DESTRUCTURED = re.compile(r"\{([^{}]{1,500})\}\s{0,20}=\s{0,20}process\.env\b")
_BEFORE, _AFTER = 200, 800


def startup_sources(target_path: Path) -> Iterator[str]:
    """Text of the source files that can run when the application starts."""
    for file_path in iter_source_files(target_path, _EXTENSIONS):
        try:
            if _is_startup_file(file_path, target_path):
                yield file_path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue


def _is_startup_file(file_path: Path, target_path: Path) -> bool:
    relative = file_path.relative_to(target_path)
    if file_path.is_symlink() or file_path.stat().st_size > _MAX_BYTES:
        return False
    return not (
        is_test_path(str(relative))
        or any(part.startswith(".") or part in _SEED_DIRNAMES for part in relative.parent.parts)
        or relative.stem.startswith("seed")
        or _is_build_configuration(file_path)
    )


def _is_build_configuration(file_path: Path) -> bool:
    # vite.config.ts sits next to package.json, unlike NestJS's src/config/app.config.ts.
    return ".config." in file_path.name and (file_path.parent / "package.json").is_file()


def reads_environment(source: str) -> bool:
    """Whether the source reads an environment variable when it runs."""
    return bool(_READS.search(source)) or has_schema(source)


def reads_build_time_environment(source: str) -> bool:
    """Whether the source reads a variable whose value is fixed when the frontend is built."""
    return bool(_BUILD_TIME_READS.search(source))


def has_schema(source: str) -> bool:
    """Whether the source checks its environment variables against a schema."""
    return bool(_SCHEMA.search(source))


def has_manual_check(source: str) -> bool:
    """Whether the source stops when at least one environment variable is missing."""
    return bool(_DIRECT_CHECK.search(source)) or any(
        _stops_when_missing(name, source[end : end + _AFTER])
        for name, end in _variables_holding_a_read(source)
    )


def _variables_holding_a_read(source: str) -> Iterator[tuple[str, int]]:
    """Name of each variable assigned from the environment, with the position after the read."""
    for read in _ANY_READ.finditer(source):
        assigned = _ASSIGNED_TO.search(source[max(0, read.start() - _BEFORE) : read.start()])
        if assigned:
            yield assigned[1], read.end()
    for match in _DESTRUCTURED.finditer(source):
        for item in match[1].split(","):
            # "NAME", "NAME = default" or "NAME: alias"
            name = item.split("=")[0].split(":")[-1].strip()
            if name.isidentifier():
                yield name, match.end()


def _stops_when_missing(name: str, following: str) -> bool:
    variable = rf"(?:self\.|this\.|\$)?{name}\b"
    return bool(
        re.search(
            rf"(?:(?:\bnot\s+|!\s*|\bempty\(\s*){variable}"
            rf"|\b{name}\s*(?:is\s+None|===?\s*(?:null|undefined))\b)"
            rf"[\s\S]{{0,300}}?{_STOP}",
            following,
        )
    )
