from radar_audit.runners.vulture_runner import VultureRunner

from tests.git_helpers import init_git_repo

_CLEAN_MODULE = "def add(a, b):\n    return a + b\n\nadd(1, 2)\n"

_DEAD_CODE_MODULE = "def add(a, b):\n    return a + b\n\ndef unused_helper():\n    return 42\n"

_UNREACHABLE_CODE_MODULE = "def f():\n    return 1\n    print('dead')\n"

_CLI_ENTRYPOINT_MODULE = (
    "import typer\n\napp = typer.Typer()\n\n\n@app.command()\ndef main():\n    print('hi')\n"
)


def test_reports_no_findings_on_clean_code(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _CLEAN_MODULE})

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[])

    assert result.raw_output["findings"] == []


def test_reports_a_finding_for_an_unused_function(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _DEAD_CODE_MODULE})

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[])

    findings = result.raw_output["findings"]
    assert any(f["name"] == "unused_helper" for f in findings)


def test_reports_a_finding_for_unreachable_code(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _UNREACHABLE_CODE_MODULE})

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[])

    findings = result.raw_output["findings"]
    assert any(f["kind"] == "unreachable_code" and f["name"] is None for f in findings)


def test_ignores_typer_command_decorated_entrypoints(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _CLI_ENTRYPOINT_MODULE})

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[])

    findings = result.raw_output["findings"]
    assert not any(f["name"] == "main" for f in findings)


_FRAMEWORK_WIRED_MODULE = (
    "from fastapi import APIRouter, FastAPI\n"
    "from pydantic import BaseModel, field_validator\n\n"
    "users_router = APIRouter()\n"
    "app = FastAPI()\n\n\n"
    "@users_router.get('/users')\n"
    "def list_users():\n    return []\n\n\n"
    "@app.exception_handler(ValueError)\n"
    "def value_error_handler(request, exc):\n    return request, exc\n\n\n"
    "class UserOut(BaseModel):\n"
    "    model_config = {}\n"
    "    name: str\n\n"
    "    @field_validator('name')\n"
    "    def strip_name(cls, value):\n        return value.strip()\n\n\n"
    "def build_wrapper():\n"
    "    def wrapper():\n        return 1\n\n"
    "    wrapper.__signature__ = None\n"
    "    return wrapper\n\n\n"
    "build_wrapper()\n"
    "print(UserOut)\n"
)


def test_ignores_symbols_wired_by_fastapi_or_pydantic(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _FRAMEWORK_WIRED_MODULE})

    result = VultureRunner().run(repo_path / "src", exclude_paths=[])

    names = {f["name"] for f in result.raw_output["findings"]}
    assert not names & {
        "list_users",
        "value_error_handler",
        "strip_name",
        "model_config",
        "__signature__",
    }


def test_reports_a_file_path_relative_to_target_path(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/a.py": _DEAD_CODE_MODULE})

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[])

    findings = result.raw_output["findings"]
    assert any(f["file"] == "a.py" for f in findings)


def test_excludes_paths_passed_via_exclude_paths(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "src/a.py": _CLEAN_MODULE,
            "src/excluded/b.py": _DEAD_CODE_MODULE,
        },
    )

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[repo_path / "src" / "excluded"])

    findings = result.raw_output["findings"]
    assert not any("excluded" in f["file"] for f in findings)


def test_reports_tool_identity():
    runner = VultureRunner()

    assert runner.tool_name == "vulture"
    assert runner.scope == "subproject"
    assert runner.supported_stacks == frozenset({"python"})


def test_excludes_a_single_file_passed_via_exclude_paths(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={"src/a.py": _CLEAN_MODULE, "src/test_a.py": _DEAD_CODE_MODULE},
    )

    runner = VultureRunner()
    result = runner.run(repo_path / "src", exclude_paths=[repo_path / "src" / "test_a.py"])

    assert result.raw_output["findings"] == []


def test_reports_paths_relative_to_the_target_whatever_the_callers_cwd(tmp_path, monkeypatch):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"backend/src/a.py": _DEAD_CODE_MODULE})
    # Same audit, launched from the repository root or from elsewhere: same finding paths.
    monkeypatch.chdir(repo_path)

    result = VultureRunner().run(repo_path / "backend", exclude_paths=[])

    assert {f["file"] for f in result.raw_output["findings"]} == {"src/a.py"}


def test_drops_serialized_model_fields_and_reports_the_count(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "src/a.py": (
                "from pydantic import BaseModel\n\n\nclass Out(BaseModel):\n    shown: str\n\n\n"
                "def unused_helper():\n    return Out\n"
            )
        },
    )

    result = VultureRunner().run(repo_path / "src", exclude_paths=[])

    names = {f["name"] for f in result.raw_output["findings"]}
    assert "shown" not in names
    assert "unused_helper" in names
    assert result.raw_output["filtered"] == {"model_field": 1}


_WORKSPACE_PYPROJECT = '[tool.uv.workspace]\nmembers = ["core", "packages/*"]\n'


def test_names_used_by_another_workspace_member_are_not_dead(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "pyproject.toml": _WORKSPACE_PYPROJECT,
            "core/core/labels.py": "LABEL = 'quality'\nFORGOTTEN = 'x'\n",
            "packages/api/api/routes.py": (
                "from core.labels import LABEL\n\n\ndef api_only_dead():\n    return LABEL\n"
            ),
        },
    )

    result = VultureRunner().run(repo_path / "core", exclude_paths=[])

    names = {f["name"] for f in result.raw_output["findings"]}
    assert names == {"FORGOTTEN"}
    assert all(not f["file"].startswith("..") for f in result.raw_output["findings"])


def test_a_repository_without_workspace_analyzes_the_target_alone(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "core/core/labels.py": "LABEL = 'quality'\n",
            "api/api/routes.py": "from core.labels import LABEL\n\nprint(LABEL)\n",
        },
    )

    result = VultureRunner().run(repo_path / "core", exclude_paths=[])

    assert {f["name"] for f in result.raw_output["findings"]} == {"LABEL"}


def test_a_broken_workspace_member_falls_back_to_the_target_alone(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "pyproject.toml": (
                '[tool.uv.workspace]\nmembers = ["core", "api", "/abs", "../out", ""]\n'
            ),
            "core/core/labels.py": "def add(a, b):\n    return a + b\n\n\nadd(1, 2)\n",
            "api/api/broken.py": "def (:\n",
        },
    )

    result = VultureRunner().run(repo_path / "core", exclude_paths=[])

    assert result.exit_code == 0
    assert result.raw_output["findings"] == []
