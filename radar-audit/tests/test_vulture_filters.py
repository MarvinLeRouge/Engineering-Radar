from radar_audit.runners.vulture_filters import drop_framework_findings

_BASES = """\
from pydantic import BaseModel


class Contract(BaseModel):
    pass
"""

_MODELS = """\
from dataclasses import dataclass

from sqlalchemy.types import String, TypeDecorator
from sqlmodel import SQLModel

from pkg.bases import Contract


class Report(Contract):
    report_url: str


class Row(SQLModel, table=True):
    title: str


@dataclass
class Plain:
    leftover: int


class Lower(TypeDecorator[str]):
    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value
"""


def _finding(file, line, kind, name):
    return {"file": file, "line": line, "kind": kind, "name": name, "confidence": 60}


def _write(tmp_path, files):
    for relative, content in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def test_model_fields_and_type_decorator_members_are_dropped(tmp_path):
    _write(tmp_path, {"pkg/bases.py": _BASES, "pkg/models.py": _MODELS})
    findings = [
        _finding("pkg/models.py", 10, "variable", "report_url"),
        _finding("pkg/models.py", 14, "variable", "title"),
        _finding("pkg/models.py", 19, "variable", "leftover"),
        _finding("pkg/models.py", 23, "variable", "impl"),
        _finding("pkg/models.py", 24, "variable", "cache_ok"),
        _finding("pkg/models.py", 26, "method", "process_bind_param"),
        _finding("pkg/models.py", 26, "variable", "dialect"),
    ]

    kept, dropped = drop_framework_findings(findings, tmp_path)

    assert [f["name"] for f in kept] == ["leftover"]
    assert dropped == {"model_field": 2, "type_decorator": 4}


def test_console_script_entry_points_are_dropped(tmp_path):
    _write(
        tmp_path,
        {
            "pyproject.toml": (
                '[project]\nname = "x"\n\n[project.scripts]\nx = "pkg.cli:entrypoint"\n'
            ),
            "pkg/cli.py": "def entrypoint():\n    pass\n\n\ndef forgotten():\n    pass\n",
        },
    )
    findings = [
        _finding("pkg/cli.py", 1, "function", "entrypoint"),
        _finding("pkg/cli.py", 5, "function", "forgotten"),
    ]

    kept, dropped = drop_framework_findings(findings, tmp_path)

    assert [f["name"] for f in kept] == ["forgotten"]
    assert dropped == {"entry_point": 1}


def test_unreadable_sources_keep_every_finding(tmp_path):
    _write(tmp_path, {"pkg/broken.py": "class (:\n", "pyproject.toml": "not = [toml"})
    findings = [
        _finding("pkg/broken.py", 1, "variable", "x"),
        _finding("pkg/missing.py", 3, "function", "y"),
        {**_finding("pkg/broken.py", 2, "unreachable_code", None)},
    ]

    kept, dropped = drop_framework_findings(findings, tmp_path)

    assert kept == findings
    assert dropped == {}


def test_class_constants_private_attributes_and_ambiguous_bases_stay_reported(tmp_path):
    _write(
        tmp_path,
        {
            "pkg/models.py": (
                "from typing import ClassVar\nfrom pydantic import BaseModel\n\n\n"
                "class Out(BaseModel):\n    LIMIT: ClassVar[int] = 3\n    _cache: int = 0\n\n\n"
                "class Row(Base):\n    leftover: int\n"
            ),
            "pkg/db.py": (
                "from sqlalchemy.orm import DeclarativeBase\n\n\n"
                "class Base(DeclarativeBase):\n    pass\n"
            ),
            "pkg/other.py": (
                "from pydantic import BaseModel\n\n\nclass Base(BaseModel):\n    pass\n"
            ),
            "tests/test_x.py": (
                "from pydantic import BaseModel\n\n\nclass Plain(BaseModel):\n    pass\n"
            ),
        },
    )
    findings = [
        _finding("pkg/models.py", 6, "variable", "LIMIT"),
        _finding("pkg/models.py", 7, "variable", "_cache"),
        _finding("pkg/models.py", 11, "variable", "leftover"),
    ]

    kept, dropped = drop_framework_findings(findings, tmp_path)

    assert kept == findings
    assert dropped == {}


def test_malformed_pyproject_shapes_keep_entry_point_findings(tmp_path):
    finding = _finding("pkg/cli.py", 1, "function", "main")
    for content in (b'project = "x"\n', b"[project]\nscripts = []\n", b"\xff\xfe[project]\n"):
        (tmp_path / "pyproject.toml").write_bytes(content)

        assert drop_framework_findings([finding], tmp_path) == ([finding], {})
