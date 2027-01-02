"""Runner for MDN HTTP Observatory, which checks the HTTP headers of the deployed application."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Literal

from radar_core.live_measurement import HTTP_OBSERVATORY

from radar_audit.deployment import deployed_host
from radar_audit.runner import RawToolOutput
from radar_audit.runners.shared import run_timed, tool_output

# Pinned: a new release can change its penalties, and with them scores nobody touched.
_VERSION = "1.7.2"


class HttpObservatoryRunner:
    """Scans the home page of the deployed application (criterion 4.6b, ADR 0016).

    Sends requests to a live site: only runs when the operator allows it.
    """

    tool_name = HTTP_OBSERVATORY
    tool_version = _VERSION
    supported_stacks: frozenset[str] = frozenset()
    scope: Literal["repo", "subproject"] = "repo"
    timeout_s = 180

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Scan the host declared in the production compose file, if there is one."""
        host = deployed_host(target_path)
        if host is None:
            return RawToolOutput(
                command=f"{self.tool_name} (no deployed address)",
                raw_output={"host": None},
                exit_code=0,
                duration_ms=0,
            )
        command = [
            "npx",
            f"--package=@mdn/mdn-http-observatory@{_VERSION}",
            "--",
            "mdn-http-observatory-scan",
            host,
        ]
        completed, duration_ms = run_timed(command, self.timeout_s)
        raw_output = {"host": host, **_scan_payload(completed)}
        return tool_output(command, raw_output, completed, duration_ms)


def _scan_payload(completed: subprocess.CompletedProcess[str]) -> dict[str, object]:
    """The scan's scores and results, without the response headers and cookies it echoes."""
    try:
        data: dict[str, Any] = json.loads(completed.stdout)
        if "error" in data:
            return {"error": str(data["error"])}
        scan = data["scan"]
        # The tool also grades 401 and 403 pages, which are not the application's home page.
        if not 200 <= scan["statusCode"] < 300:
            return {"error": f"Unexpected HTTP status {scan['statusCode']}"}
        return {
            "algorithm_version": scan["algorithmVersion"],
            "grade": scan["grade"],
            "score": scan["score"],
            "tests": [
                {
                    "name": name,
                    "result": test["result"],
                    "score_modifier": test["scoreModifier"] or 0,
                }
                for name, test in data["tests"].items()
            ],
        }
    except ValueError, KeyError, TypeError, AttributeError:
        return {"error": "Unreadable scan output", "stderr": completed.stderr}
