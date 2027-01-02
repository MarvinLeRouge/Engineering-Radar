import json

import pytest
from radar_audit.runners import http_observatory_runner
from radar_audit.runners.http_observatory_runner import HttpObservatoryRunner


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "docker-compose.prod.yml").write_text(
        "services:\n  app:\n    labels:\n"
        "      traefik.http.routers.app.rule: Host(`app.example.com`)\n"
    )
    return tmp_path


def _scan(status=200):
    return json.dumps(
        {
            "scan": {
                "algorithmVersion": 6,
                "grade": "B",
                "score": 75,
                "statusCode": status,
                "responseHeaders": {"set-cookie": "session=secret"},
            },
            "tests": {
                "content-security-policy": {
                    "pass": False,
                    "result": "csp-not-implemented",
                    "scoreModifier": -25,
                    "data": None,
                },
                "cookies": {
                    "pass": True,
                    "result": "cookies-not-found",
                    "scoreModifier": None,
                    "data": {"session": "secret"},
                },
            },
        }
    )


def test_scans_the_deployed_host(repo, fake_tool):
    calls = fake_tool(http_observatory_runner, stdout=_scan())

    result = HttpObservatoryRunner().run(repo, [])

    assert calls == [
        [
            "npx",
            "--package=@mdn/mdn-http-observatory@1.7.2",
            "--",
            "mdn-http-observatory-scan",
            "app.example.com",
        ]
    ]
    assert result.raw_output == {
        "host": "app.example.com",
        "algorithm_version": 6,
        "grade": "B",
        "score": 75,
        "tests": [
            {
                "name": "content-security-policy",
                "result": "csp-not-implemented",
                "score_modifier": -25,
            },
            {"name": "cookies", "result": "cookies-not-found", "score_modifier": 0},
        ],
    }


def test_response_headers_and_cookies_are_not_stored(repo, fake_tool):
    fake_tool(http_observatory_runner, stdout=_scan())
    assert "secret" not in json.dumps(HttpObservatoryRunner().run(repo, []).raw_output)


def test_nothing_is_called_without_a_deployed_host(tmp_path, fake_tool):
    calls = fake_tool(http_observatory_runner)

    result = HttpObservatoryRunner().run(tmp_path, [])

    assert calls == []
    assert result.raw_output == {"host": None}


@pytest.mark.parametrize(
    ("stdout", "error"),
    [
        ('{"error": "The site seems to be down."}', "The site seems to be down."),
        (_scan(status=403), "Unexpected HTTP status 403"),
        ("npm error", "Unreadable scan output"),
        ("[]", "Unreadable scan output"),
    ],
)
def test_a_failed_scan_is_recorded_as_an_error(repo, fake_tool, stdout, error):
    fake_tool(http_observatory_runner, stdout=stdout, returncode=1)

    raw_output = HttpObservatoryRunner().run(repo, []).raw_output

    assert raw_output["error"] == error
    assert "stdout" not in raw_output
    assert "tests" not in raw_output
