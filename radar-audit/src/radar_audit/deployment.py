"""Where a repository is deployed, read from its production Docker Compose file."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import yaml

_PROD_COMPOSE_CANDIDATES = (
    "docker-compose.prod.yml",
    "docker-compose.production.yml",
    "compose.prod.yml",
    "compose.prod.yaml",
)


def find_prod_compose(target_path: Path) -> Path | None:
    """Find the repository's production Docker Compose file, if any.

    Shared by criteria 7.2 (D11) and 9.3, which both use its presence as the
    signal for "this repo deploys a long-lived service" -- 9.3's health-check
    criterion is N/A using the same reasoning D11 already established for 7.2.
    """
    for candidate in _PROD_COMPOSE_CANDIDATES:
        candidate_path = target_path / candidate
        if candidate_path.is_file():
            return candidate_path
    return None


_ROUTER_RULE_KEY = re.compile(r"traefik\.http\.routers\.[^.]+\.rule")
_RULE_HOST = re.compile(r"\bHost\(`([^`]+)`")
# The address comes from the audited repository and ends up on a command line: dot-separated
# labels only, which leaves out options, ports, paths, variables, IP addresses and localhost.
_HOST_NAME = re.compile(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?")
_LOCAL_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home.arpa")


def deployed_host(target_path: Path) -> str | None:
    """Public host name of the production Traefik rule, preferring one without a path."""
    compose_path = find_prod_compose(target_path)
    if compose_path is None:
        return None
    for rule in sorted(_router_rules(compose_path), key=lambda rule: "Path" in rule):
        match = _RULE_HOST.search(rule)
        if match and _is_public_host_name(match[1]):
            return match[1]
    return None


def _is_public_host_name(host: str) -> bool:
    name = host.lower()
    return (
        len(name) <= 253
        and _HOST_NAME.fullmatch(name) is not None
        and not name.endswith(_LOCAL_SUFFIXES)
    )


def _router_rules(compose_path: Path) -> Iterator[str]:
    try:
        data = yaml.safe_load(compose_path.read_text())
    except OSError, ValueError, yaml.YAMLError:
        return
    for service in _mapping(_mapping(data).get("services")).values():
        for label in _labels(_mapping(service).get("labels")):
            key, _, rule = label.partition("=")
            if _ROUTER_RULE_KEY.fullmatch(key.strip()):
                yield rule


def _mapping(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _labels(labels: object) -> list[str]:
    """Compose labels as `key=value` strings, written as a list or as a mapping."""
    if isinstance(labels, dict):
        return [f"{key}={value}" for key, value in labels.items()]
    return [str(label) for label in labels] if isinstance(labels, list) else []
