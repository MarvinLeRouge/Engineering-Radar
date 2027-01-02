from datetime import UTC, datetime

import pytest
from radar_core.live_measurement import get_live_measurement
from radar_core.models.audit import Audit, ToolResult
from radar_core.models.repository import Repository

RAN_AT = datetime(2027, 1, 2, 15, 0, tzinfo=UTC)
SCAN = {"host": "app.example.com", "tests": []}


@pytest.fixture
def measure(db_session):
    repo = Repository(name="repo", path="/tmp/repo")
    db_session.add(repo)
    db_session.commit()
    audit = Audit(repository_id=repo.id, commit_sha="a" * 40)
    db_session.add(audit)
    db_session.commit()

    def _measure(raw_output, criterion_name="HTTP security headers"):
        db_session.add(
            ToolResult(
                audit_id=audit.id,
                subproject_path=".",
                tool_name="mdn-http-observatory",
                tool_version="1.7.2",
                command="stub",
                raw_output=raw_output,
                exit_code=0,
                ran_at=RAN_AT,
                duration_ms=1,
            )
        )
        db_session.commit()
        return get_live_measurement(db_session, audit.id, criterion_name)

    return _measure


def test_returns_the_host_and_the_date(measure):
    measurement = measure(SCAN)
    assert (measurement.host, measurement.measured_at) == ("app.example.com", RAN_AT)


def test_other_criteria_have_no_live_measurement(measure):
    assert measure(SCAN, "SAST findings") is None


@pytest.mark.parametrize("raw_output", [{"host": None}, {"host": "app.example.com", "error": "x"}])
def test_a_scan_without_result_is_not_a_measurement(measure, raw_output):
    assert measure(raw_output) is None
