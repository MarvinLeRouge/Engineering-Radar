from types import SimpleNamespace

import pytest
from radar_audit import cli
from radar_audit.cli import app
from radar_audit.scoring import NoAuditFoundError
from typer.testing import CliRunner

from tests.git_helpers import init_git_repo

runner = CliRunner()


@pytest.fixture
def batch(tmp_path, monkeypatch):
    """Three listed repositories, with the audit and scoring steps recorded instead of run."""
    names = ["repo-a", "repo-b", "repo-d"]
    for name in names:
        init_git_repo(tmp_path / "repos" / name)
    config_path = tmp_path / "portfolio.yaml"
    config_path.write_text(
        f"repos_root: {tmp_path / 'repos'}\nrepositories:\n"
        + "".join(f"  - name: {name}\n" for name in [*names, "repo-c"])
    )
    monkeypatch.setenv("RADAR_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    calls: list[tuple[str, str]] = []
    failing: dict[str, Exception] = {}

    def fake_execute_audit(session, config, repo_name, runners):
        calls.append(("run", repo_name))
        if ("run", repo_name) in failing:
            raise failing[("run", repo_name)]
        return SimpleNamespace(id=1)

    def fake_score_repository(session, repo_name):
        calls.append(("score", repo_name))
        if ("score", repo_name) in failing:
            raise failing[("score", repo_name)]
        return SimpleNamespace(global_score=7.5)

    monkeypatch.setattr(cli, "execute_audit", fake_execute_audit)
    monkeypatch.setattr(cli, "score_repository", fake_score_repository)
    return SimpleNamespace(config=str(config_path), calls=calls, failing=failing)


def test_audit_runs_every_repository_then_scores_every_one(batch):
    result = runner.invoke(app, ["audit", "repo-a", "repo-b", "repo-d", "--config", batch.config])

    assert result.exit_code == 0
    assert batch.calls == [
        ("run", "repo-a"),
        ("run", "repo-b"),
        ("run", "repo-d"),
        ("score", "repo-a"),
        ("score", "repo-b"),
        ("score", "repo-d"),
    ]
    assert "repo-b: run ok, score 75/100" in result.stdout


def test_run_and_score_take_several_names_in_typed_order(batch):
    assert runner.invoke(app, ["run", "repo-d", "repo-a", "--config", batch.config]).exit_code == 0
    assert (
        runner.invoke(app, ["score", "repo-b", "repo-d", "--config", batch.config]).exit_code == 0
    )

    assert batch.calls == [
        ("run", "repo-d"),
        ("run", "repo-a"),
        ("score", "repo-b"),
        ("score", "repo-d"),
    ]


def test_duplicate_names_run_once(batch):
    result = runner.invoke(app, ["run", "repo-a", "repo-a", "--config", batch.config])

    assert result.exit_code == 0
    assert batch.calls == [("run", "repo-a")]


def test_all_scores_every_listed_repository(batch):
    result = runner.invoke(app, ["score", "--all", "--config", batch.config])

    assert result.exit_code == 0
    assert batch.calls == [("score", n) for n in ["repo-a", "repo-b", "repo-d", "repo-c"]]


def test_unknown_name_stops_an_audit_before_anything_runs(batch):
    result = runner.invoke(app, ["audit", "repo-a", "repo-x", "--config", batch.config])

    assert result.exit_code == 1
    assert "repo-x" in result.stderr
    assert batch.calls == []


def test_failed_run_is_not_scored_and_the_batch_goes_on(batch):
    batch.failing[("run", "repo-b")] = FileNotFoundError("semgrep not found")

    result = runner.invoke(app, ["audit", "repo-a", "repo-b", "repo-d", "--config", batch.config])

    assert result.exit_code == 1
    assert ("score", "repo-b") not in batch.calls
    assert ("score", "repo-d") in batch.calls
    assert "Error: repo-b: semgrep not found" in result.stderr
    assert "repo-b: run failed, not scored" in result.stdout


def test_failed_score_does_not_stop_the_next_scores(batch):
    batch.failing[("score", "repo-a")] = NoAuditFoundError("no audit for repo-a")

    result = runner.invoke(app, ["score", "repo-a", "repo-b", "--config", batch.config])

    assert result.exit_code == 1
    assert batch.calls == [("score", "repo-a"), ("score", "repo-b")]
    assert "repo-a: score failed" in result.stdout


def test_audit_dry_run_prints_plans_and_scores_nothing(batch):
    result = runner.invoke(
        app, ["audit", "repo-a", "repo-b", "--dry-run", "--config", batch.config]
    )

    assert result.exit_code == 0
    assert "Repository: repo-a" in result.stdout
    assert "Repository: repo-b" in result.stdout
    assert batch.calls == []


def test_failed_run_in_run_mode_says_nothing_about_scoring(batch):
    batch.failing[("run", "repo-b")] = FileNotFoundError("semgrep not found")

    result = runner.invoke(app, ["run", "repo-a", "repo-b", "--config", batch.config])

    assert result.exit_code == 1
    assert "repo-b: run failed\n" in result.stdout


def test_score_only_reads_the_database_not_portfolio_yaml(batch):
    result = runner.invoke(app, ["score", "repo-x", "repo-a", "--config", "/nonexistent.yaml"])

    assert result.exit_code == 0
    assert batch.calls == [("score", "repo-x"), ("score", "repo-a")]


@pytest.mark.parametrize("args", [[], ["repo-a", "--all"]])
def test_names_and_all_are_exclusive_and_one_is_required(batch, args):
    result = runner.invoke(app, ["audit", *args, "--config", batch.config])

    assert result.exit_code == 2
    assert batch.calls == []


def test_score_failure_alone_fails_an_audit(batch):
    batch.failing[("score", "repo-d")] = NoAuditFoundError("no audit for repo-d")

    result = runner.invoke(app, ["audit", "repo-a", "repo-d", "--config", batch.config])

    assert result.exit_code == 1
    assert "repo-d: run ok, score failed" in result.stdout
