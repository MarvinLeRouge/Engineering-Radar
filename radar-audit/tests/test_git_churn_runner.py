import os
import subprocess

from radar_audit.runners.git_churn_runner import GitChurnRunner

from tests.git_helpers import init_git_repo


def _git(repo, *args, date=None):
    env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else None
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=env)


def _commit(repo, file, content, date):
    path = repo / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", f"change {file}", date=date)


def _repo_with_old_history(tmp_path):
    repo = tmp_path / "repo"
    init_git_repo(repo)
    _git(repo, "commit", "--amend", "-q", "--no-edit", date="2024-01-01T12:00:00+00:00")
    return repo


def test_counts_commits_per_file_from_the_repository_root(tmp_path):
    repo = _repo_with_old_history(tmp_path)
    _commit(repo, "backend/src/é a.py", "1", "2024-02-01T12:00:00+00:00")
    _commit(repo, "backend/src/é a.py", "2", "2024-02-02T12:00:00+00:00")
    _commit(repo, "b.py", "1", "2024-02-03T12:00:00+00:00")

    result = GitChurnRunner().run(repo, exclude_paths=[])

    assert result.exit_code == 0
    assert result.raw_output == {
        "window_days": 180,
        "commits_per_file": {".gitkeep": 1, "backend/src/é a.py": 2, "b.py": 1},
    }


def test_window_ends_at_the_audited_commit_not_today(tmp_path):
    repo = _repo_with_old_history(tmp_path)
    _commit(repo, "a.py", "1", "2024-03-01T12:00:00+00:00")
    # 2024-03-04 is exactly 180 days before the last commit: 03-01 is out, 03-05 is in.
    _commit(repo, "a.py", "2", "2024-03-05T12:00:00+00:00")
    _commit(repo, "a.py", "3", "2024-08-31T12:00:00+00:00")

    result = GitChurnRunner().run(repo, exclude_paths=[])

    assert result.raw_output["commits_per_file"] == {"a.py": 2}


def test_a_commit_with_an_old_date_does_not_hide_the_commits_before_it(tmp_path):
    repo = _repo_with_old_history(tmp_path)
    _commit(repo, "a.py", "1", "2024-08-01T12:00:00+00:00")
    _commit(repo, "a.py", "2", "2020-01-01T12:00:00+00:00")
    _commit(repo, "a.py", "3", "2024-08-31T12:00:00+00:00")

    result = GitChurnRunner().run(repo, exclude_paths=[])

    assert result.raw_output["commits_per_file"] == {"a.py": 2}


def test_merge_commits_do_not_count(tmp_path):
    repo = _repo_with_old_history(tmp_path)
    _git(repo, "switch", "-q", "-c", "topic")
    _commit(repo, "a.py", "1", "2024-02-01T12:00:00+00:00")
    _git(repo, "switch", "-q", "-")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "topic", date="2024-02-02T12:00:00+00:00")

    result = GitChurnRunner().run(repo, exclude_paths=[])

    assert result.raw_output["commits_per_file"]["a.py"] == 1


def test_shallow_clone_reports_an_error_instead_of_a_low_churn(tmp_path):
    repo = _repo_with_old_history(tmp_path)
    _commit(repo, "a.py", "1", "2024-02-01T12:00:00+00:00")
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{repo}", str(clone))

    result = GitChurnRunner().run(clone, exclude_paths=[])

    assert result.exit_code != 0
    assert "commits_per_file" not in result.raw_output


def test_directory_without_git_reports_an_error(tmp_path):
    result = GitChurnRunner().run(tmp_path, exclude_paths=[])

    assert result.exit_code != 0
    assert "commits_per_file" not in result.raw_output


def test_reports_tool_identity():
    runner = GitChurnRunner()

    assert runner.tool_name == "git-churn"
    assert runner.scope == "repo"
