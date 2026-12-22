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


def _signals(output):
    return {f["path"]: f["signal"] for f in output["files"]}


_DB_CONFTEST = """\
import pytest
from alembic import command


def _migrate(url):
    command.upgrade(url, "head")


@pytest.fixture
def db_session(tmp_path):
    _migrate(f"sqlite:///{tmp_path}/t.db")
    yield object()


@pytest.fixture
def client(db_session):
    from fastapi.testclient import TestClient
    yield TestClient(object())


@pytest.fixture
def plain():
    return 1
"""


def test_a_conftest_fixture_creating_a_real_database_classifies_its_users(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/conftest.py": _DB_CONFTEST,
            "tests/test_store.py": "def test_store(db_session): pass\n",
            "tests/api/test_routes.py": "def test_route(client): pass\n",
            "tests/test_used.py": (
                "import pytest\n\n@pytest.mark.usefixtures('db_session')\ndef test_x(): pass\n"
            ),
            "tests/test_pure.py": "def test_pure(plain): pass\n",
        },
    )

    assert _signals(output) == {
        "tests/api/test_routes.py": "real-database",
        "tests/test_pure.py": None,
        "tests/test_store.py": "real-database",
        "tests/test_used.py": "real-database",
    }


def test_an_http_client_counts_only_without_mocks(tmp_path):
    client = "from fastapi.testclient import TestClient\nclient = TestClient(app)\n"
    output = _run(
        tmp_path,
        {
            "tests/test_real.py": client + "def test_a(): pass\n",
            "tests/test_mocked.py": (
                "from unittest.mock import patch\n" + client + "def test_a(): pass\n"
            ),
            "tests/test_overridden.py": (
                client + "app.dependency_overrides[x] = y\ndef test_a(): pass\n"
            ),
        },
    )

    assert _signals(output) == {
        "tests/test_mocked.py": None,
        "tests/test_overridden.py": None,
        "tests/test_real.py": "http-client",
    }


def test_a_real_database_counts_even_beside_mocks(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/conftest.py": _DB_CONFTEST,
            "tests/test_mix.py": (
                "from unittest.mock import patch\n\ndef test_mix(db_session): pass\n"
            ),
        },
    )

    assert _signals(output) == {"tests/test_mix.py": "real-database"}


def test_js_backend_signals_and_nest_e2e_spec_files(tmp_path):
    output = _run(
        tmp_path,
        {
            "api/package.json": '{"dependencies": {"@nestjs/core": "11"}}',
            "api/test/app.e2e-spec.ts": "import request from 'supertest'\n",
            "api/test/mocked.e2e-spec.ts": "import request from 'supertest'\njest.mock('./db')\n",
            "api/src/repo.test.ts": (
                "import { PrismaClient } from '@prisma/client'\nconst db = new PrismaClient()\n"
            ),
            "api/src/pure.test.ts": "test('x', () => {})\n",
        },
    )

    assert _signals(output) == {
        "api/src/pure.test.ts": None,
        "api/src/repo.test.ts": "real-database",
        "api/test/app.e2e-spec.ts": "http-client",
        "api/test/mocked.e2e-spec.ts": None,
    }


def test_php_signals_and_name_based_rules_keep_their_label(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/Unit/RepoTest.php": "<?php\nuse RefreshDatabase;\n",
            "tests/Unit/HttpTest.php": "<?php\n$this->getJson('/api/x');\n",
            "tests/Unit/PureTest.php": "<?php\n",
            "tests/Feature/FlowTest.php": "<?php\n",
            "tests/integration/test_flow.py": "def test_x(): pass\n",
            "tests/test_marked.py": (
                "import pytest\n\n@pytest.mark.integration\ndef test_x(): pass\n"
            ),
        },
    )

    assert _signals(output) == {
        "tests/Feature/FlowTest.php": "directory",
        "tests/Unit/HttpTest.php": "http-client",
        "tests/Unit/PureTest.php": None,
        "tests/Unit/RepoTest.php": "real-database",
        "tests/integration/test_flow.py": "directory",
        "tests/test_marked.py": "marker",
    }
    assert output["integration_test_files"] == 5


def test_database_words_in_strings_or_comments_do_not_count(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/test_paths.py": (
                "# runs alembic migrations? no: create_engine( is only text\n"
                "PATH = 'radar-core/alembic/env.py'\n"
                "SRC = 'command.upgrade(cfg)\\ncreate_engine(url)'\n"
                "def test_x(monkeypatch):\n"
                "    monkeypatch.setenv('DB', 'sqlite:///x.db')\n"
            ),
        },
    )

    assert _signals(output) == {"tests/test_paths.py": None}


def test_python_mock_forms_and_http_verbs(tmp_path):
    client = "from fastapi.testclient import TestClient\nclient = TestClient(app)\n"
    output = _run(
        tmp_path,
        {
            "tests/test_module_mock.py": "from unittest import mock\n" + client,
            "tests/test_mocker.py": client + "def test_a(mocker): pass\n",
            "tests/test_patch_verb.py": client + "def test_a():\n    client.patch('/x')\n",
        },
    )

    assert _signals(output) == {
        "tests/test_mocker.py": None,
        "tests/test_module_mock.py": None,
        "tests/test_patch_verb.py": "http-client",
    }


def test_a_mocking_conftest_fixture_disqualifies_the_http_client(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/conftest.py": (
                "import pytest\nfrom fastapi.testclient import TestClient\n\n"
                "@pytest.fixture\ndef client():\n"
                "    app.dependency_overrides[svc] = fake\n    return TestClient(app)\n"
            ),
            "tests/test_api.py": "def test_a(client): pass\n",
        },
    )

    assert _signals(output) == {"tests/test_api.py": None}


def test_fixture_resolution_forms(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/conftest.py": (
                "import pytest\nimport pytest_asyncio\nfrom sqlalchemy import create_engine\n\n"
                "@pytest.fixture\ndef db():\n    return create_engine('sqlite://')\n\n"
                "@pytest.fixture(name='store')\ndef _store_fixture():\n"
                "    return create_engine('sqlite://')\n\n"
                "@pytest_asyncio.fixture\nasync def adb():\n"
                "    return create_engine('sqlite://')\n\n"
                "@pytest.fixture\ndef a(b): pass\n\n@pytest.fixture\ndef b(a): pass\n"
            ),
            "tests/sub/conftest.py": (
                "import pytest\n\n@pytest.fixture\ndef db(db):\n    return db\n"
            ),
            "tests/sub/test_override.py": "def test_x(db): pass\n",
            "tests/test_alias.py": "def test_x(store): pass\n",
            "tests/test_async.py": "async def test_x(adb): pass\n",
            "tests/test_dynamic.py": "def test_x(request):\n    request.getfixturevalue('db')\n",
            "tests/test_pytestmark.py": (
                "import pytest\npytestmark = pytest.mark.usefixtures('db')\ndef test_x(): pass\n"
            ),
            "tests/test_cycle.py": "def test_x(a): pass\n",
        },
    )

    assert _signals(output) == {
        "tests/sub/test_override.py": "real-database",
        "tests/test_alias.py": "real-database",
        "tests/test_async.py": "real-database",
        "tests/test_cycle.py": None,
        "tests/test_dynamic.py": "real-database",
        "tests/test_pytestmark.py": "real-database",
    }


def test_an_autouse_database_fixture_classifies_every_test_below_it(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/conftest.py": (
                "import pytest\nfrom alembic import command\n\n"
                "@pytest.fixture(autouse=True)\ndef migrated():\n    command.upgrade(cfg, 'head')\n"
            ),
            "tests/test_any.py": "def test_x(): pass\n",
        },
    )

    assert _signals(output) == {"tests/test_any.py": "real-database"}


def test_js_signals_need_real_construction_and_own_code_mocks(tmp_path):
    output = _run(
        tmp_path,
        {
            "api/package.json": '{"dependencies": {"fastify": "5"}}',
            "api/src/typed.test.ts": (
                "import type { PrismaClient } from '@prisma/client'\nconst db = { q: jest.fn() }\n"
            ),
            "api/src/sentry.test.ts": (
                "import request from 'supertest'\njest.mock('@sentry/core')\n"
            ),
            "api/src/inject.test.ts": "const res = await app.inject({ url: '/health' })\n",
            "api/src/di.test.ts": "const svc = TestBed.inject(Service)\n",
            "api/src/worker.test.ts": "const pool = new Pool(4)\n",
            "api/src/pg.test.ts": "import { Pool } from 'pg'\nconst pool = new Pool()\n",
        },
    )

    assert _signals(output) == {
        "api/src/di.test.ts": None,
        "api/src/inject.test.ts": "http-client",
        "api/src/pg.test.ts": "real-database",
        "api/src/sentry.test.ts": "http-client",
        "api/src/typed.test.ts": None,
        "api/src/worker.test.ts": None,
    }


def test_php_chained_http_calls_and_migration_traits(tmp_path):
    output = _run(
        tmp_path,
        {
            "tests/Unit/AuthTest.php": "<?php\n$this->actingAs($u)->get('/me');\n",
            "tests/Unit/MigrateTest.php": "<?php\nuse DatabaseMigrations;\n",
        },
    )

    assert _signals(output) == {
        "tests/Unit/AuthTest.php": "http-client",
        "tests/Unit/MigrateTest.php": "real-database",
    }


def _routes(output):
    return output["route_groups"], output["reached_route_groups"]


def test_fastapi_route_groups_with_router_prefixes(tmp_path):
    output = _run(
        tmp_path,
        {
            "app/caches.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(\n    prefix='/caches', tags=['x']\n)\n\n"
                "@router.get('/{cache_id}')\ndef one(): pass\n"
            ),
            "app/caches_search.py": (
                "from .caches import router\n\n@router.post(\n    '/by-filter'\n)\ndef s(): pass\n"
            ),
            "app/main.py": (
                "from fastapi import FastAPI\napp = FastAPI()\n\n"
                "@app.get('/api/v1/health')\ndef h(): pass\n\n"
                "@app.get('/theme-init.js')\ndef static(): pass\n"
            ),
            "app/users.py": (
                "from fastapi import APIRouter\nrouter = APIRouter()\n\n"
                "@router.get('/users/{user_id}')\ndef u(): pass\n"
            ),
            "tests/integration/test_caches.py": (
                "def test_a(client):\n    client.get(f'/caches/{1}')\n"
            ),
            "tests/test_users.py": "def test_a(client):\n    client.get('/users/1')\n",
        },
    )

    assert _routes(output) == (["caches", "health", "users"], ["caches"])


def test_js_and_php_route_groups(tmp_path):
    output = _run(
        tmp_path,
        {
            "api/package.json": '{"dependencies": {"fastify": "5"}}',
            "api/src/app.ts": (
                "await app.register(authRoutes, { prefix: '/auth' })\napp.get('/health', handler)\n"
            ),
            "api/src/routes/auth.ts": "typed.post('/login', handler)\n",
            "api/src/keys.controller.ts": "@Controller('keys')\nexport class KeysController {}\n",
            "api/tests/integration/auth.test.ts": "await request(app).post('/auth/login')\n",
            "routes/api.php": (
                "<?php\nRoute::prefix('summits')->group(fn () => null);\n"
                "Route::apiResource('peaks', PeakController::class);\n"
            ),
            "tests/Feature/PeakTest.php": "<?php\n$this->getJson('/api/peaks');\n",
        },
    )

    assert _routes(output) == (["auth", "health", "keys", "peaks", "summits"], ["auth", "peaks"])


def test_no_routes_gives_empty_route_groups(tmp_path):
    output = _run(tmp_path, {"lib/core.py": "def f(): pass\n", "tests/test_core.py": ""})

    assert _routes(output) == ([], [])


def test_routes_mounted_elsewhere_are_reached_by_their_full_path(tmp_path):
    output = _run(
        tmp_path,
        {
            "app/main.py": (
                "from fastapi import FastAPI\nfrom .users import router\napp = FastAPI()\n"
                "app.include_router(router, prefix='/users')\n\n"
                "@app.get('/health')\ndef h(): pass\n\n"
                "@app.get('/docs', include_in_schema=False)\ndef docs(): pass\n"
            ),
            "app/users.py": (
                "from fastapi import APIRouter\nfrom unittest import mock\nrouter = APIRouter()\n\n"
                "@router.get('/me')\ndef me(): pass\n\n"
                "@mock.patch('builtins.open')\ndef helper(): pass\n"
            ),
            "tests/integration/test_users.py": (
                "BASE = 'http://localhost'\n\ndef test_a(client):\n"
                "    client.get(f'{BASE}/users/me')\n"
            ),
        },
    )

    assert _routes(output) == (["health", "me"], ["me"])


def test_frontend_code_and_comments_declare_no_routes(tmp_path):
    output = _run(
        tmp_path,
        {
            "web/package.json": '{"dependencies": {"vue": "3"}}',
            "web/src/nav.ts": "router.get('/users')\n",
            "api/package.json": '{"dependencies": {"express": "5"}}',
            "api/src/app.ts": (
                "// app.get('/commented')\n/* router.post('/blocked') */\napp.get('/items', h)\n"
            ),
            "api/tests/integration/items.test.ts": (
                "import { users } from '../src/users'\nawait request(app).get('/items')\n"
            ),
        },
    )

    assert _routes(output) == (["items"], ["items"])


def test_a_repository_cloned_under_a_tests_folder_still_declares_routes(tmp_path):
    repo_path = tmp_path / "tests" / "repo"
    init_git_repo(
        repo_path,
        files={
            "app/main.py": "@app.get('/health')\ndef h(): pass\n",
            "tests/integration/test_health.py": "def test_a(client):\n    client.get('/health')\n",
        },
    )

    output = IntegrationTestRunner().run(repo_path, exclude_paths=[]).raw_output

    assert _routes(output) == (["health"], ["health"])
