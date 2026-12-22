from radar_audit.runners.integration_test_runner import IntegrationTestRunner

from tests.git_helpers import init_git_repo


def test_classifies_python_by_directory_name(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "tests/test_unit.py": "def test_unit():\n    assert True\n",
            "tests/integration/test_flow.py": "def test_flow():\n    assert True\n",
        },
    )

    runner = IntegrationTestRunner()
    result = runner.run(repo_path, exclude_paths=[])

    assert result.raw_output["total_test_files"] == 2
    assert result.raw_output["integration_test_files"] == 1


def test_classifies_python_by_pytest_marker(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "tests/test_unit.py": "def test_unit():\n    assert True\n",
            "tests/test_flow.py": (
                "import pytest\n\n\n@pytest.mark.integration\ndef test_flow():\n    assert True\n"
            ),
        },
    )

    runner = IntegrationTestRunner()
    result = runner.run(repo_path, exclude_paths=[])

    assert result.raw_output["total_test_files"] == 2
    assert result.raw_output["integration_test_files"] == 1


def test_classifies_javascript_by_integration_naming(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "src/add.test.js": "test('adds', () => {});\n",
            "src/flow.integration.test.js": "test('flow', () => {});\n",
        },
    )

    runner = IntegrationTestRunner()
    result = runner.run(repo_path, exclude_paths=[])

    assert result.raw_output["total_test_files"] == 2
    assert result.raw_output["integration_test_files"] == 1


def test_classifies_php_feature_vs_unit_by_pest_convention(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "tests/Unit/CalculatorTest.php": "<?php\n",
            "tests/Feature/FlowTest.php": "<?php\n",
        },
    )

    runner = IntegrationTestRunner()
    result = runner.run(repo_path, exclude_paths=[])

    assert result.raw_output["total_test_files"] == 2
    assert result.raw_output["integration_test_files"] == 1


def test_reports_zero_when_no_test_files_exist(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"src/add.py": "def add(a, b):\n    return a + b\n"})

    runner = IntegrationTestRunner()
    result = runner.run(repo_path, exclude_paths=[])

    assert result.raw_output["total_test_files"] == 0
    assert result.raw_output["integration_test_files"] == 0


def test_classification_unaffected_by_ancestor_directory_name(tmp_path):
    """A repo checked out under a parent directory named `integration` must not be
    misclassified: only path components inside the repo itself matter (regression
    test for the bug where `_classify` read `file_path.parts` instead of the path
    relative to `target_path`).
    """
    fixture_files = {"tests/test_unit.py": "def test_unit():\n    assert True\n"}

    neutral_repo_path = tmp_path / "neutral" / "repo"
    init_git_repo(neutral_repo_path, files=fixture_files)
    neutral_result = IntegrationTestRunner().run(neutral_repo_path, exclude_paths=[])

    integration_repo_path = tmp_path / "integration" / "repo"
    init_git_repo(integration_repo_path, files=fixture_files)
    integration_result = IntegrationTestRunner().run(integration_repo_path, exclude_paths=[])

    assert integration_result.raw_output["integration_test_files"] == 0
    assert (
        integration_result.raw_output["integration_test_files"]
        == neutral_result.raw_output["integration_test_files"]
    )
    assert (
        integration_result.raw_output["total_test_files"]
        == neutral_result.raw_output["total_test_files"]
    )


def test_reports_tool_identity():
    runner = IntegrationTestRunner()

    assert runner.tool_name == "integration-test-heuristic"
    assert runner.scope == "repo"
    assert runner.supported_stacks == frozenset({"python", "javascript", "php"})


def _run(tmp_path, files):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files=files)
    return IntegrationTestRunner().run(repo_path, exclude_paths=[]).raw_output


def test_a_marker_quoted_in_a_string_is_not_an_integration_test(tmp_path):
    # The runner's own tests hold the marker as fixture text.
    output = _run(
        tmp_path,
        {"tests/test_runner.py": 'FIXTURE = "@pytest.mark.integration"\n\ndef test_x(): pass\n'},
    )

    assert (output["total_test_files"], output["integration_test_files"]) == (1, 0)


def test_a_module_level_pytestmark_is_an_integration_test(tmp_path):
    output = _run(
        tmp_path,
        {"tests/test_flow.py": "import pytest\n\npytestmark = [pytest.mark.integration]\n"},
    )

    assert output["integration_test_files"] == 1


def test_e2e_smoke_and_playwright_specs_are_left_out(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/test_unit.py": "def test_unit(): pass\n",
            "e2e/login.spec.ts": "test('x', () => {})\n",
            "backend/tests/smoke/test_up.py": "def test_up(): pass\n",
            "tests/ui.spec.ts": "import { test } from '@playwright/test'\n",
        },
    )

    assert (output["total_test_files"], output["integration_test_files"]) == (1, 0)
    assert output["excluded"] == {"e2e_or_smoke": 3, "frontend": 0}


def test_frontend_tests_are_left_out_and_backend_js_tests_counted(tmp_path):
    output = _run(
        tmp_path,
        {
            "frontend/package.json": '{"dependencies": {"vue": "3"}}',
            "frontend/src/App.spec.ts": "test('x', () => {})\n",
            "api/package.json": '{"dependencies": {"fastify": "5"}}',
            "api/src/routes.test.ts": "test('x', () => {})\n",
            "api/test/integration/flow.test.ts": "test('x', () => {})\n",
        },
    )

    assert (output["total_test_files"], output["integration_test_files"]) == (2, 1)
    assert output["excluded"] == {"e2e_or_smoke": 0, "frontend": 1}


def test_a_frontend_package_with_a_server_framework_counts_as_backend(tmp_path):
    output = _run(
        tmp_path,
        {
            "package.json": '{"dependencies": {"vue": "3", "express": "5"}}',
            "src/server.test.js": "test('x', () => {})\n",
        },
    )

    assert output["total_test_files"] == 1


def test_marker_forms_that_count_and_those_that_do_not(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/test_multiline.py": (
                "import pytest\n\npytestmark = [\n"
                "    pytest.mark.slow,\n    pytest.mark.integration,\n]\n"
            ),
            "tests/test_method.py": (
                "import pytest\n\nclass TestX:\n"
                "    @pytest.mark.integration()\n    def test_a(self): pass\n"
            ),
            "tests/test_docstring.py": 'X = """\n@pytest.mark.integration\n"""\n',
            "tests/test_comment.py": (
                "import pytest\n\npytestmark = pytest.mark.slow  # pytest.mark.integration\n"
            ),
        },
    )

    assert [f["path"] for f in output["files"] if f["is_integration"]] == [
        "tests/test_method.py",
        "tests/test_multiline.py",
    ]


def test_nearest_package_json_wins_and_unreadable_ones_count_as_backend(tmp_path):
    output = _run(
        tmp_path,
        {
            "package.json": '{"dependencies": {"vue": "3"}}',
            "server/package.json": '{"dependencies": {"express": "5"}}',
            "server/a.test.js": "",
            "broken/package.json": "{not json",
            "broken/b.test.js": "",
            "listy/package.json": "[]",
            "listy/c.test.js": "",
            "src/d.test.js": "",
        },
    )

    assert output["total_test_files"] == 3
    assert output["excluded"]["frontend"] == 1


def test_e2e_must_be_a_directory_and_matching_ignores_case(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/test_e2e.py": "def test_x(): pass\n",
            "tests/E2E/test_flow.py": "def test_x(): pass\n",
            "tests/test_quotes_playwright.py": "X = '@playwright/test'\n",
        },
    )

    assert output["total_test_files"] == 2
    assert output["excluded"]["e2e_or_smoke"] == 1


def test_only_frontend_tests_leaves_nothing_to_count(tmp_path):
    output = _run(
        tmp_path,
        {"package.json": '{"dependencies": {"vue": "3"}}', "src/App.spec.ts": ""},
    )

    assert (output["total_test_files"], output["excluded"]["frontend"]) == (0, 1)
