import os
import subprocess
import time
from pathlib import Path

import pytest
from radar_audit.runners.shared import (
    relativize_file_field,
    relativize_path_keys,
    run_in_process_group,
    run_timed,
)


def test_relativize_file_field_converts_an_absolute_path_under_target_path():
    target_path = Path("/repo")
    items = [{"file": "/repo/src/a.py", "line": 1}]

    relativize_file_field(items, target_path)

    assert items[0]["file"] == "src/a.py"


def test_relativize_file_field_leaves_an_already_relative_path_unchanged():
    target_path = Path("/repo")
    items = [{"file": "src/a.py", "line": 1}]

    relativize_file_field(items, target_path)

    assert items[0]["file"] == "src/a.py"


def test_relativize_file_field_leaves_a_path_outside_target_path_unchanged():
    target_path = Path("/repo")
    items = [{"file": "/elsewhere/a.py", "line": 1}]

    relativize_file_field(items, target_path)

    assert items[0]["file"] == "/elsewhere/a.py"


def test_relativize_file_field_skips_items_with_no_file_key():
    target_path = Path("/repo")
    items = [{"line": 1}]

    relativize_file_field(items, target_path)

    assert items == [{"line": 1}]


def test_relativize_file_field_skips_a_none_file_value():
    target_path = Path("/repo")
    items = [{"file": None, "line": 1}]

    relativize_file_field(items, target_path)

    assert items[0]["file"] is None


def test_relativize_file_field_uses_a_custom_key():
    target_path = Path("/repo")
    items = [{"path": "/repo/src/a.py"}]

    relativize_file_field(items, target_path, key="path")

    assert items[0]["path"] == "src/a.py"


def test_relativize_path_keys_converts_absolute_keys_to_relative():
    target_path = Path("/repo")
    mapping = {"/repo/src/a.py": {"sloc": 10}}

    result = relativize_path_keys(mapping, target_path)

    assert result == {"src/a.py": {"sloc": 10}}


def test_relativize_path_keys_leaves_an_already_relative_key_unchanged():
    target_path = Path("/repo")
    mapping = {"src/a.py": {"sloc": 10}}

    result = relativize_path_keys(mapping, target_path)

    assert result == {"src/a.py": {"sloc": 10}}


def test_run_timed_gives_the_tool_an_empty_stdin_instead_of_the_terminal(monkeypatch):
    # npx asks "Ok to proceed?" on a terminal stdin and waits until the timeout.
    calls: list[dict[str, object]] = []
    real_popen = subprocess.Popen

    def spy_popen(command: list[str], **kwargs: object) -> subprocess.Popen[str]:
        calls.append(kwargs)
        return real_popen(["true"], **kwargs)

    monkeypatch.setattr(subprocess, "Popen", spy_popen)

    run_timed(["npx", "--package=eslint", "--", "eslint", "."], timeout_s=10)

    assert calls[0]["stdin"] is subprocess.DEVNULL


def test_timeout_kills_a_grandchild_that_holds_the_output_pipes(tmp_path):
    # The grandchild inherits stdout: plain subprocess.run would wait for it for 30 s.
    marker = tmp_path / "grandchild.pid"
    command = ["bash", "-c", f"sleep 30 & echo $! > {marker}; wait"]
    start = time.monotonic()

    with pytest.raises(subprocess.TimeoutExpired):
        run_in_process_group(command, timeout_s=1)

    assert time.monotonic() - start < 10
    grandchild_pid = int(marker.read_text())
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(grandchild_pid, 0)


def test_run_in_process_group_returns_output_and_exit_code(tmp_path):
    completed = run_in_process_group(
        ["bash", "-c", "echo out; echo err >&2; exit 3"], timeout_s=10, cwd=tmp_path
    )

    assert (completed.returncode, completed.stdout, completed.stderr) == (3, "out\n", "err\n")
