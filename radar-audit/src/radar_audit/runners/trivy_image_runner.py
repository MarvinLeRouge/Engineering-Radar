"""Runner for Trivy, which scans a locally built Docker image for HIGH and CRITICAL CVEs."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Literal

import yaml

from radar_audit.runner import RawToolOutput
from radar_audit.runners.docker_support import run_docker_command


class TrivyImageRunner:
    """Scans an already-built local Docker image for HIGH/CRITICAL CVEs (criterion 4.4).

    Never builds an image itself -- if no locally built image matching the
    subproject is found, reports `image_found: False` rather than triggering a
    build (per the precondition documented in toolchain.md).

    Subproject-scoped so a monorepo with several container images (e.g. a
    separate backend/ and frontend/ image) gets each one scanned under its own
    ToolResult, rather than a single ambiguous repo-wide lookup. The image is
    the one the local compose file builds from the subproject's directory (the
    Dockerfile's folder); without a compose build, it is matched by the
    subproject's own directory name. Not tied to any particular stack: a
    Dockerfile/image isn't a language-specific artifact.
    """

    tool_name = "trivy-image"
    tool_version = "1.0.0"
    supported_stacks: frozenset[str] = frozenset({"python", "javascript", "php", "unknown"})
    scope: Literal["repo", "subproject"] = "subproject"
    timeout_s = 180

    def __init__(self) -> None:
        # Instance state, not module/class state: DEFAULT_RUNNERS builds one
        # instance per CLI process and reuses it across every subproject of
        # one `radar-audit run <repo>` invocation, so this safely resets
        # between separate CLI invocations. The one gap is `--all`, which
        # reuses this same instance across *different* repositories in one
        # process: two unrelated repos that happened to tag an image with the
        # exact same name would see the second one skipped as a false
        # "duplicate". Accepted as a narrow, unlikely edge case rather than
        # threading repo identity through the whole ToolRunner protocol.
        self._scanned_images: set[str] = set()

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Finds the subproject's local Docker image and scans it with Trivy through Docker."""
        image = self._find_local_image(target_path)
        if image is None:
            return RawToolOutput(
                command="trivy image (skipped, no local image found)",
                raw_output={"image_found": False},
                exit_code=0,
                duration_ms=0,
            )
        if image in self._scanned_images:
            return RawToolOutput(
                command="trivy image (skipped, already scanned for a sibling subproject)",
                raw_output={"image_found": False},
                exit_code=0,
                duration_ms=0,
            )
        self._scanned_images.add(image)

        args = [
            "-v",
            "/var/run/docker.sock:/var/run/docker.sock",
            "aquasec/trivy",
            "image",
            "--format",
            "json",
            "--severity",
            "HIGH,CRITICAL",
            "--scanners",
            "vuln",
            image,
        ]
        completed, duration_ms = run_docker_command(args, timeout_s=self.timeout_s)

        try:
            data = json.loads(completed.stdout)
        except json.JSONDecodeError:
            return RawToolOutput(
                command="docker run ... trivy image",
                raw_output={"image_found": True, "image": image, "stdout": completed.stdout},
                exit_code=completed.returncode,
                duration_ms=duration_ms,
            )

        vulnerabilities = []
        for result in data.get("Results", []) or []:
            for vuln in result.get("Vulnerabilities", []) or []:
                vulnerabilities.append(
                    {
                        "id": vuln["VulnerabilityID"],
                        "severity": vuln["Severity"],
                        "pkg": vuln["PkgName"],
                        "fix_version": vuln.get("FixedVersion") or None,
                        "status": vuln.get("Status") or None,
                    }
                )

        return RawToolOutput(
            command="docker run ... trivy image",
            raw_output={"image_found": True, "image": image, "vulnerabilities": vulnerabilities},
            exit_code=completed.returncode,
            duration_ms=duration_ms,
        )

    def _find_local_image(self, target_path: Path) -> str | None:
        own_name = target_path.name.lower()
        if not own_name:
            return None
        completed = subprocess.run(
            ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=10,
        )
        lines = completed.stdout.splitlines()

        # The repository's local compose file is the source of truth when it builds
        # images: a sub-project with no service building from its directory has no
        # image, rather than borrowing an unrelated one by name.
        compose_images = _compose_image_candidates(target_path)
        if compose_images is not None:
            return _first_compose_match(lines, compose_images)
        return self._match_by_directory_name(lines, target_path, own_name)

    def _match_by_directory_name(
        self, lines: list[str], target_path: Path, own_name: str
    ) -> str | None:
        # No compose build: guess from directory names. Trying the compound key
        # first resolves a nested subproject precisely
        # (e.g. "geochallenge-tracker-backend", not just "backend",
        # which would also match an unrelated repo's own "backend" image on
        # the same machine); falling back to the plain name preserves the
        # original single-image-per-repo behavior for the root subproject.
        parent_name = target_path.parent.name.lower() if target_path.parent != target_path else ""
        if parent_name and parent_name != own_name:
            compound_name = f"{parent_name}-{own_name}"
            for line in lines:
                repository = line.split(":", 1)[0].lower()
                if self._matches_name(repository, compound_name) or repository.endswith(
                    f"/{parent_name}/{own_name}"
                ):
                    return line.strip()

        for line in lines:
            repository = line.split(":", 1)[0].lower()
            if self._matches_name(repository, own_name):
                return line.strip()
        return None

    @staticmethod
    def _matches_name(repository: str, name: str) -> bool:
        # A precise component match, not a bare substring: a repo's root
        # subproject name (e.g. "geochallenge-tracker") must not match a
        # sibling subproject's own hyphenated image ("geochallenge-tracker-
        # backend") just because it happens to be a substring of it.
        return (
            repository == name or repository.endswith(f"-{name}") or repository.endswith(f"/{name}")
        )


# Local development compose files only: production files pull registry images
# that are not built on the auditing machine.
_COMPOSE_FILENAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")


def _compose_image_candidates(target_path: Path) -> list[str] | None:
    """Image names of the compose services built from target_path, best first.

    None when the repository has no readable compose file building any image,
    so the caller falls back to guessing from directory names.
    """
    loaded = _load_compose_builds(target_path)
    if loaded is None:
        return None
    repo_root, data, built = loaded

    declared_name = data.get("name")
    raw_project = declared_name if isinstance(declared_name, str) else repo_root.name
    project = re.sub(r"[^a-z0-9_-]", "", raw_project.lower())
    target = target_path.resolve()
    own_name = target_path.name.lower()
    matching = [
        (name, service)
        for name, service in built.items()
        if _dockerfile_dir(repo_root, service["build"]) == target
    ]
    # Several services can share one Dockerfile (e.g. a dashboard built twice with
    # different args): the one named after the directory is the canonical image.
    matching.sort(key=lambda item: str(item[0]).lower() != own_name)
    return [_service_image(project, name, service) for name, service in matching]


def _load_compose_builds(
    target_path: Path,
) -> tuple[Path, dict[str, Any], dict[str, dict[str, Any]]] | None:
    """(repository root, compose data, services with a build) of the local compose file."""
    repo_root = next(
        (d for d in (target_path, *target_path.parents) if (d / ".git").exists()), None
    )
    if repo_root is None:
        return None
    data = _read_compose(repo_root)
    if data is None:
        return None
    built = _built_services(data)
    return (repo_root, data, built) if built else None


def _built_services(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    services = data.get("services")
    if not isinstance(services, dict):
        return {}
    return {
        name: service
        for name, service in services.items()
        if isinstance(service, dict) and service.get("build")
    }


def _read_compose(repo_root: Path) -> dict[str, Any] | None:
    compose_path = next(
        (repo_root / n for n in _COMPOSE_FILENAMES if (repo_root / n).is_file()), None
    )
    if compose_path is None:
        return None
    try:
        data = yaml.safe_load(compose_path.read_text())
    except OSError, UnicodeDecodeError, yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def _service_image(project: str, name: str, service: dict[str, Any]) -> str:
    image = service.get("image")
    if isinstance(image, str):
        # An interpolated tag (app:${TAG:-latest}) is unknown here: match on the name alone.
        return image.split(":${", 1)[0]
    return f"{project}-{name}".lower()


def _first_compose_match(lines: list[str], candidates: list[str]) -> str | None:
    for candidate in candidates:
        for line in lines:
            if _same_image(line.strip(), candidate):
                return line.strip()
    return None


def _dockerfile_dir(repo_root: Path, build: Any) -> Path | None:
    if isinstance(build, str):
        build = {"context": build}
    if not isinstance(build, dict):
        return None
    context = repo_root / str(build.get("context") or ".")
    dockerfile = str(build.get("dockerfile") or "Dockerfile")
    return (context / dockerfile).resolve().parent


def _same_image(local: str, candidate: str) -> bool:
    """Compare image references, ignoring the tag when the candidate names none."""
    if ":" in candidate.rsplit("/", 1)[-1]:
        return local.lower() == candidate.lower()
    return local.rsplit(":", 1)[0].lower() == candidate.lower()
