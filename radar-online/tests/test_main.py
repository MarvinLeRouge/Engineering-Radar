from pathlib import Path

from fastapi.testclient import TestClient
from radar_online.main import app


def test_health_answers_under_the_api_prefix() -> None:
    response = TestClient(app).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_docs_are_served_under_the_api_prefix() -> None:
    assert TestClient(app).get("/api/openapi.json").status_code == 200


def test_the_container_never_trusts_every_proxy() -> None:
    # '*' would make uvicorn take the leftmost X-Forwarded-For, which the client writes.
    # Trusted proxies come from FORWARDED_ALLOW_IPS in app.env instead.
    dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text()

    assert "forwarded-allow-ips" not in dockerfile
