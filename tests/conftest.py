import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import DATA, Repository


@pytest.fixture(scope="session", autouse=True)
def original_files():
    def snapshot():
        return {p.name: p.read_bytes() for p in DATA.glob("*.json")}

    before = snapshot()
    yield
    assert snapshot() == before


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "actions_log.jsonl")


@pytest.fixture
def client(repo):
    with TestClient(create_app(repo)) as client:
        yield client


@pytest.fixture
def call(client):
    def post(tool, who="ST001", role="teen", **args):
        body = {"caller_id": who, "role": role, "args": args}
        response = client.post("/tools/" + tool, json=body)
        assert response.status_code == 200
        return response.json()
    return post
