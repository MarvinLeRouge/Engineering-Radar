import pytest
from radar_audit.normalizers.shared import get_criterion, get_or_create_scoring_run
from radar_audit.normalizers.structured_logging import normalize_structured_logging
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.models.audit import Audit
from radar_core.models.repository import Repository

from tests.finding_helpers import no_findings, single_repo_level_finding


def _make_scoring_run_and_criterion(db_session, repo_path):
    repo = Repository(name="repo", path=str(repo_path))
    db_session.add(repo)
    db_session.commit()
    db_session.refresh(repo)

    audit = Audit(repository_id=repo.id, commit_sha="a" * 40, is_dirty=False)
    db_session.add(audit)
    db_session.commit()
    db_session.refresh(audit)

    methodology_version = seed_taxonomy(db_session)
    scoring_run = get_or_create_scoring_run(db_session, audit, methodology_version)
    criterion = get_criterion(
        db_session,
        methodology_version.id,
        "Observability / operations",
        "Structured logging",
    )
    return scoring_run, criterion


def test_no_manifest_at_all_scores_four(db_session, tmp_path):
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0
    assert score.na_reason is None


def test_structlog_in_pyproject_toml_scores_ten(db_session, tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["structlog>=24.1"]\n')
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_loguru_in_requirements_txt_scores_ten(db_session, tmp_path):
    (tmp_path / "requirements.txt").write_text("loguru==0.7.2\n")
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_winston_in_package_json_scores_ten(db_session, tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"winston": "^3.13.0"}}')
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_pino_in_package_json_dev_dependencies_scores_ten(db_session, tmp_path):
    (tmp_path / "package.json").write_text('{"devDependencies": {"pino": "^9.0.0"}}')
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_unrelated_python_dependency_scores_four(db_session, tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["fastapi>=0.110"]\n')
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def test_structured_logging_in_a_backend_subproject_directory_scores_ten(db_session, tmp_path):
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()
    (backend_dir / "requirements.txt").write_text("structlog==24.1.0\n")
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_not_detected_explains_score_with_a_repo_level_finding(db_session, tmp_path):
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert single_repo_level_finding(db_session, criterion).severity == "LOW"


def test_detected_creates_no_finding(db_session, tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["structlog>=24.1"]\n')
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert no_findings(db_session, criterion)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_php_json_formatter_in_env_template_scores_ten(db_session, tmp_path):
    _write(
        tmp_path / "docker" / "env" / "app.env.example",
        "LOG_CHANNEL=stderr\nLOG_STDERR_FORMATTER=Monolog\\Formatter\\JsonFormatter\n",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_php_json_formatter_in_logging_config_scores_ten(db_session, tmp_path):
    _write(
        tmp_path / "config" / "logging.php",
        "<?php\n\nuse Monolog\\Formatter\\JsonFormatter;\n\n"
        "return ['channels' => ['stderr' => ['formatter' => JsonFormatter::class]]];\n",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0


def test_php_default_logging_config_scores_four(db_session, tmp_path):
    _write(
        tmp_path / "config" / "logging.php",
        "<?php\n\nreturn ['channels' => ['stderr' => "
        "['formatter' => env('LOG_STDERR_FORMATTER')]]];\n",
    )
    _write(tmp_path / ".env.example", "LOG_CHANNEL=stack\nLOG_LEVEL=debug\n")
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def test_php_json_formatter_only_in_vendor_scores_four(db_session, tmp_path):
    _write(
        tmp_path / "vendor" / "some" / "package" / "config" / "logging.php",
        "<?php\n\nreturn ['formatter' => \\Monolog\\Formatter\\JsonFormatter::class];\n",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def test_php_json_formatter_commented_out_in_env_template_scores_four(db_session, tmp_path):
    _write(
        tmp_path / ".env.example",
        "# LOG_STDERR_FORMATTER=Monolog\\Formatter\\JsonFormatter\n",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def _fastify_app(repo_path, source, *, path="apps/api/src/app.ts", dependency="fastify"):
    api = repo_path / "apps" / "api"
    api.mkdir(parents=True)
    (repo_path / "package.json").write_text('{"workspaces": ["apps/*"]}')
    (api / "package.json").write_text(f'{{"dependencies": {{"{dependency}": "^5.0.0"}}}}')
    file_path = repo_path / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(source)


@pytest.mark.parametrize(
    "options",
    [
        "{ logger: true }",
        "{ logger: env.NODE_ENV !== 'test' }",
        "{ logger: { level: 'info' } }",
        "{ loggerInstance: pino() }",
    ],
)
def test_fastify_app_with_its_logger_enabled_scores_ten(db_session, tmp_path, options):
    _fastify_app(tmp_path, f"import Fastify from 'fastify';\nconst app = Fastify({options});\n")
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 10.0
    assert no_findings(db_session, criterion)


@pytest.mark.parametrize(
    "source",
    [
        "import Fastify from 'fastify';\nexport const app = Fastify({ logger: false });\n",
        "const Fastify = require('fastify');\nmodule.exports = Fastify();\n",
        "import express from 'express';\nconst app = express({ logger: true });\n",
    ],
)
def test_fastify_logger_left_off_or_no_fastify_import_scores_four(db_session, tmp_path, source):
    _fastify_app(tmp_path, source)
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def test_fastify_logger_only_in_a_test_file_does_not_count(db_session, tmp_path):
    _fastify_app(
        tmp_path,
        "import Fastify from 'fastify';\nconst app = Fastify({ logger: true });\n",
        path="apps/api/tests/app.test.ts",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0


def test_fastify_logger_without_the_fastify_dependency_does_not_count(db_session, tmp_path):
    _fastify_app(
        tmp_path,
        "import Fastify from 'fastify';\nconst app = Fastify({ logger: true });\n",
        dependency="express",
    )
    scoring_run, criterion = _make_scoring_run_and_criterion(db_session, tmp_path)

    score = normalize_structured_logging(db_session, scoring_run, criterion, [])

    assert score.value == 4.0
