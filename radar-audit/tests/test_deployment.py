import pytest
from radar_audit.deployment import deployed_host


def _compose(tmp_path, *rules):
    labels = "".join(
        f'      - "traefik.http.routers.r{i}.rule={rule}"\n' for i, rule in enumerate(rules)
    )
    (tmp_path / "docker-compose.prod.yml").write_text(
        f"services:\n  app:\n    image: app\n    labels:\n      - traefik.enable=true\n{labels}"
    )
    return tmp_path


def test_reads_the_host_of_the_production_compose_file(tmp_path):
    assert deployed_host(_compose(tmp_path, "Host(`app.example.com`)")) == "app.example.com"


def test_prefers_the_rule_without_a_path(tmp_path):
    repo = _compose(
        tmp_path, "Host(`api.example.com`) && PathPrefix(`/api`)", "Host(`www.example.com`)"
    )
    assert deployed_host(repo) == "www.example.com"


def test_falls_back_to_a_rule_with_a_path(tmp_path):
    repo = _compose(tmp_path, "Host(`api.example.com`) && PathPrefix(`/api`)")
    assert deployed_host(repo) == "api.example.com"


def test_reads_labels_written_as_a_mapping(tmp_path):
    (tmp_path / "docker-compose.prod.yml").write_text(
        "services:\n  app:\n    labels:\n"
        "      traefik.http.routers.app.rule: Host(`app.example.com`)\n"
    )
    assert deployed_host(tmp_path) == "app.example.com"


@pytest.mark.parametrize(
    "host",
    [
        "${DOMAIN}",
        "--headers",
        "app.example.com/path",
        "app.example.com:8080",
        "app.example.com;id",
        "user@app.example.com",
        "localhost",
        "127.0.0.1",
        "app.example.local",
        "nas.lan",
        "nas.home.arpa",
    ],
)
def test_refuses_anything_but_a_public_host_name(tmp_path, host):
    assert deployed_host(_compose(tmp_path, f"Host(`{host}`)")) is None


@pytest.mark.parametrize(
    "content",
    [
        "services: [",
        "date: 2027-13-45",
        "just text",
        "services:\n  app: null\n",
        "services:\n  app:\n    image: x\n",
    ],
)
def test_no_host_in_an_unusable_compose_file(tmp_path, content):
    (tmp_path / "docker-compose.prod.yml").write_text(content)
    assert deployed_host(tmp_path) is None


def test_no_host_without_a_production_compose_file(tmp_path):
    assert deployed_host(tmp_path) is None
