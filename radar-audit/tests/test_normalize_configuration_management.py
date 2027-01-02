"""12.2 Environment separation and 12.3 Config validation at startup."""

import time

import pytest
from radar_audit.normalizers.config_validation import normalize_config_validation
from radar_audit.normalizers.environment_reads import (
    has_manual_check,
    has_schema,
    reads_environment,
    startup_sources,
)
from radar_audit.normalizers.environment_separation import normalize_environment_separation
from radar_audit.normalizers.shared import get_criterion, get_or_create_scoring_run
from radar_audit.taxonomy.seed import seed_taxonomy
from radar_core.enums import FindingSeverity
from radar_core.models.audit import Audit
from radar_core.models.repository import Repository

from tests.finding_helpers import no_findings, single_repo_level_finding

PROD = "docker-compose.prod.yml"
READS = {"app.py": 'import os\nLEVEL = os.environ.get("LOG_LEVEL", "info")\n'}


@pytest.fixture
def run(db_session, tmp_path):
    """Write the files, then score the criterion; returns (score, criterion)."""

    def _run(normalizer, criterion_name, files):
        for name, content in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        repository = Repository(name="repo", path=str(tmp_path))
        db_session.add(repository)
        db_session.commit()
        audit = Audit(repository_id=repository.id, commit_sha="a" * 40, is_dirty=False)
        db_session.add(audit)
        db_session.commit()
        version = seed_taxonomy(db_session)
        scoring_run = get_or_create_scoring_run(db_session, audit, version)
        criterion = get_criterion(
            db_session, version.id, "Configuration management", criterion_name
        )
        return normalizer(db_session, scoring_run, criterion, []), criterion

    return _run


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ([PROD, ".env.example", "docker/env/app.env.example"], 10.0),
        ([PROD, "backend/.env.example", ".env.prod.example"], 10.0),
        ([PROD, ".env.sample", "secrets.env.template"], 10.0),
        ([PROD, ".env.example"], 5.0),
        ([PROD, "ops/secrets.env.example"], 5.0),
        ([PROD, ".env.example", ".env.test.example"], 5.0),
        ([PROD], 0.0),
        ([".env.example"], 10.0),
        ([".env.testing.example"], 0.0),
        (["tests/.env.example"], 0.0),
        ([], 0.0),
    ],
)
def test_environment_separation_levels(db_session, run, files, expected):
    score, criterion = run(
        normalize_environment_separation,
        "Environment separation",
        {**READS, **dict.fromkeys(files, "")},
    )

    assert score.na_reason is None
    assert score.value == expected
    if expected == 10.0:
        assert no_findings(db_session, criterion)
    else:
        single_repo_level_finding(db_session, criterion)


@pytest.mark.parametrize("files", [{}, {PROD: ""}, {"tests/test_app.py": READS["app.py"]}])
def test_environment_separation_is_na_without_any_configuration(db_session, run, files):
    score, criterion = run(normalize_environment_separation, "Environment separation", files)

    assert score.na_reason is not None
    assert no_findings(db_session, criterion)


SCHEMAS = {
    "pydantic": ("config.py", "class Settings(BaseSettings):\n    port: int\n"),
    "zod": ("src/env.ts", "const result = envSchema.safeParse(process.env);\n"),
    "envalid": ("src/env.js", "const env = cleanEnv(process.env, { PORT: port() });\n"),
    "zod mapping": ("src/env.ts", "export const env = s.parse({ PORT: process.env.PORT });\n"),
    "nest config file": ("src/config/env.config.ts", "export default s.parse(process.env);\n"),
    "fastify": ("src/app.ts", "import fastifyEnv from '@fastify/env';\n"),
    "nest": ("src/app.module.ts", "ConfigModule.forRoot({\n  validationSchema: schema,\n})\n"),
}
CHECKS = {
    "python index": ("app.py", 'TOKEN = os.environ["TOKEN"]\n'),
    "python raise": (
        "app.py",
        'url = os.environ.get("URL")\nif not url:\n    raise RuntimeError("URL")\n',
    ),
    "python exit": (
        "app.py",
        'key = os.getenv("KEY")\nif key is None:\n    print("KEY")\n    sys.exit(1)\n',
    ),
    "js throw": (
        "src/auth.ts",
        "const secret = process.env.SECRET;\nif (!secret) {\n  throw new Error('SECRET');\n}\n",
    ),
    "js bracket": (
        "src/auth.ts",
        "const secret = process.env['SECRET'];\nif (!secret) {\n  process.exit(1);\n}\n",
    ),
    "laravel": ("config/app.php", "<?php return ['key' => Env::getOrFail('APP_KEY')];\n"),
    "php empty": (
        "config/app.php",
        "<?php $key = env('APP_KEY');\nif (empty($key)) {\n  throw new Exception();\n}\n",
    ),
    "php throw": ("config/app.php", "<?php $key = env('APP_KEY') ?? throw new Exception();\n"),
    "js direct": ("src/a.ts", "if (!process.env.SECRET) {\n  throw new Error('SECRET');\n}\n"),
    "js loop": (
        "src/a.ts",
        "for (const k of REQUIRED) {\n  if (!process.env[k]) throw new Error(k);\n}\n",
    ),
    "js destructured": (
        "src/a.ts",
        "const { PORT = '1', SECRET: key } = process.env;\nif (!key) throw new Error('SECRET');\n",
    ),
    "js next line": (
        "src/a.ts",
        "const secret =\n  process.env.SECRET;\nif (!secret) throw new Error('SECRET');\n",
    ),
    "nest getOrThrow": (
        "src/a.ts",
        "ConfigModule.forRoot({ isGlobal: true });\nthis.config.getOrThrow('JWT');\n",
    ),
    "python direct": ("app.py", 'if not os.getenv("X"):\n    raise RuntimeError("X")\n'),
    "python walrus": ("app.py", 'if not (x := os.getenv("X")):\n    raise RuntimeError("X")\n'),
    "python not in": ("app.py", 'if "X" not in os.environ:\n    raise RuntimeError("X")\n'),
    "python list": (
        "app.py",
        "missing = [v for v in NAMES if not os.getenv(v)]\nif missing:\n    sys.exit(1)\n",
    ),
    "python attribute": (
        "app.py",
        'self.token = os.getenv("T")\nif not self.token:\n    raise RuntimeError("T")\n',
    ),
}
UNCHECKED = {
    "default": ("app.py", READS["app.py"]),
    "delete": ("app.py", 'del os.environ["MODE"]\n'),
    "conditional": ("app.py", 'MODE = os.environ["M"] if "M" in os.environ else ""\n'),
    "write": ("app.py", 'os.environ["MODE"] = "x"\n'),
    "one value parsed": ("src/a.js", "const limits = JSON.parse(process.env.LIMITS);\n"),
    "unrelated throw": (
        "src/a.ts",
        "const level = process.env.LEVEL;\nif (!user) {\n  throw new Error('user');\n}\n",
    ),
    "laravel": ("config/app.php", "<?php return ['key' => env('APP_KEY')];\n"),
}


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        *[pytest.param(f, 10.0, id=f"schema {n}") for n, f in SCHEMAS.items()],
        *[pytest.param(f, 5.0, id=f"check {n}") for n, f in CHECKS.items()],
        *[pytest.param(f, 0.0, id=f"none {n}") for n, f in UNCHECKED.items()],
    ],
)
def test_config_validation_levels(db_session, run, file, expected):
    score, criterion = run(
        normalize_config_validation, "Config validation at startup", dict([file])
    )

    assert score.na_reason is None
    assert score.value == expected
    if expected == 10.0:
        assert no_findings(db_session, criterion)
    else:
        severity = FindingSeverity.LOW if expected else FindingSeverity.MEDIUM
        assert single_repo_level_finding(db_session, criterion).severity == severity


@pytest.mark.parametrize(
    "name",
    [
        "venv/lib/settings.py",
        "tests/test_app.py",
        "database/seeders/seed.py",
        "prisma/seed-admin.py",
        ".github/sync.py",
    ],
)
def test_config_validation_ignores_files_that_do_not_run_at_startup(db_session, run, name):
    score, criterion = run(
        normalize_config_validation, "Config validation at startup", {name: READS["app.py"]}
    )

    assert score.na_reason is not None
    assert no_findings(db_session, criterion)


def test_config_validation_ignores_the_frontend_and_build_configuration(db_session, run):
    score, _ = run(
        normalize_config_validation,
        "Config validation at startup",
        {
            "src/main.ts": "const url = import.meta.env.VITE_URL;\n",
            "package.json": "{}",
            "src/react.js": "const url = process.env.REACT_APP_URL;\n",
            "vite.config.ts": "const ci = process.env.CI;\n",
        },
    )

    assert score.na_reason is not None


def test_environment_separation_counts_the_build_time_variables_of_a_frontend(db_session, run):
    files = {PROD: "", "src/App.vue": "const url = import.meta.env.VITE_URL;\n"}
    score, _ = run(normalize_environment_separation, "Environment separation", files)

    assert score.na_reason is None
    assert score.value == 0.0


def test_environment_separation_ignores_the_variables_vite_defines_itself(db_session, run):
    files = {PROD: "", "src/main.ts": "if (import.meta.env.PROD) start();\n"}
    score, _ = run(normalize_environment_separation, "Environment separation", files)

    assert score.na_reason is not None


@pytest.mark.parametrize(
    "unit",
    [
        "a:1,",
        "class A(b,\n",
        "env(x,",
        "environ[x,",
        "{a,",
        "!",
        "x=process.env.A;",
        "!process.env.A;",
        "{a}=process.env;",
    ],
)
def test_detection_stays_fast_on_minified_or_hostile_files(unit):
    source = "process.env.PORT;" + unit * (300_000 // len(unit))

    start = time.perf_counter()
    assert reads_environment(source)
    assert not has_schema(source)
    assert not has_manual_check(source)
    assert time.perf_counter() - start < 3


def test_unreadable_linked_and_oversized_files_are_skipped(tmp_path):
    (tmp_path / "latin.py").write_bytes(b"# \xe9\n")
    (tmp_path / "large.js").write_text("a" * 600_000)
    outside = tmp_path.parent / f"{tmp_path.name}-outside.py"
    outside.write_text(READS["app.py"])
    (tmp_path / "link.py").symlink_to(outside)
    (tmp_path / "app.py").write_text(READS["app.py"])

    assert list(startup_sources(tmp_path)) == [READS["app.py"]]
