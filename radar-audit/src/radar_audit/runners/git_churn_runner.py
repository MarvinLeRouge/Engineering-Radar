"""Runner counting, for each file, the recent commits that changed it (git churn)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from radar_audit.runner import RawToolOutput
from radar_audit.runners.shared import raw_fallback, run_timed, tool_output

_WINDOW_DAYS = 180


class GitChurnRunner:
    """Counts commits per file over the 180 days before the audited commit (criterion 5.1).

    The window ends at HEAD's date, not today, so auditing the same commit later gives
    the same result. Merge commits are left out: they repeat the changes they bring in.
    """

    # shortcut: a renamed file starts again from zero, follow renames if hotspots go missing.

    tool_name = "git-churn"
    tool_version = "1.0.0"
    supported_stacks: frozenset[str] = frozenset()
    scope: Literal["repo", "subproject"] = "repo"
    timeout_s = 60

    def run(self, target_path: Path, exclude_paths: list[Path]) -> RawToolOutput:
        """Count the commits of each file, keyed by its path from the repository root."""
        git = ["git", "-C", str(target_path)]
        head_command = [*git, "log", "-1", "--format=%cI"]
        head, head_ms = run_timed(head_command, self.timeout_s)
        if head.returncode != 0:
            return tool_output(head_command, raw_fallback(head), head, head_ms)

        shallow, _ = run_timed([*git, "rev-parse", "--is-shallow-repository"], self.timeout_s)
        if shallow.stdout.strip() != "false":
            return RawToolOutput(
                command=" ".join(head_command),
                raw_output={"error": "shallow clone: its history is too short to measure churn"},
                exit_code=1,
                duration_ms=head_ms,
            )

        since = datetime.fromisoformat(head.stdout.strip()) - timedelta(days=_WINDOW_DAYS)
        command = [
            *git,
            "log",
            "--no-merges",
            "--no-renames",
            "--no-show-signature",
            "--relative",
            "--name-only",
            "--format=",
            "-z",
            # Not --since: it stops at the first old commit, hiding any recent one behind it.
            f"--since-as-filter={since.isoformat()}",
        ]
        completed, duration_ms = run_timed(command, self.timeout_s)
        if completed.returncode != 0:
            return tool_output(command, raw_fallback(completed), completed, duration_ms)

        commits_per_file = Counter(path for path in completed.stdout.split("\0") if path)
        return tool_output(
            command,
            {"window_days": _WINDOW_DAYS, "commits_per_file": dict(commits_per_file)},
            completed,
            duration_ms,
        )
