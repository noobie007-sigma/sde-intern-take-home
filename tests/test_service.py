import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import load


@pytest.mark.parametrize("value", [None, "false", "TRUE", "true"])
def test_docs_opt_in(monkeypatch, repo, value):
    if value is None:
        monkeypatch.delenv("ALCOVIA_ENABLE_DOCS", raising=False)
    else:
        monkeypatch.setenv("ALCOVIA_ENABLE_DOCS", value)

    with TestClient(create_app(repo)) as client:
        docs = client.get("/docs")
        schema = client.get("/openapi.json")
        assert client.get("/redoc").json()["error"]["code"] == "not_found"
        if value == "true":
            assert docs.status_code == schema.status_code == 200
            assert "SwaggerUIBundle" in docs.text and "/openapi.json" in docs.text
            assert schema.json()["info"]["title"] == "Alcovia Tool Service"
        else:
            for response in (docs, schema):
                assert response.json()["error"]["code"] == "not_found"


def test_discovery(client):
    items = client.get("/tools").json()
    assert len(items) == 8
    tools = {item["name"]: item for item in items}
    for sample in load("sample_calls"):
        tool = tools[sample["tool"]]
        assert tool["description"]
        schema = tool["parameters"]
        assert schema["type"] == "object" and not schema["additionalProperties"]
        assert set(schema.get("required", [])) <= set(sample["request"]["args"])
        assert set(sample["request"]["args"]) <= set(schema["properties"])
    assert "from" in tools["get_progress"]["parameters"]["properties"]


def test_reset(client, repo, call):
    original = call("list_sessions", "ST014", student_id="ST014")
    for sample in load("sample_calls")[5:]:
        assert client.post("/tools/" + sample["tool"], json=sample["request"]).json()["ok"]
    assert len(repo.actions) == 3
    assert call("list_sessions", "ST014", student_id="ST014") != original
    for _ in range(2):
        assert client.post("/reset").json() == {"ok": True, "data": {}}
        assert call("list_sessions", "ST014", student_id="ST014") == original
        assert not repo.actions
        assert repo.log_path.read_bytes() == b""


@pytest.mark.parametrize("tool,args", [
    ("list_students", {"name": " "}), ("list_students", {"role": "coach"}),
    ("search_faqs", {"query": ""}), ("get_roadmap", {}),
    ("list_sessions", {"student_id": "ST001", "status": "cancelled"}),
    ("log_feedback", {"student_id": "ST001", "text": "   "}),
    ("escalate_to_coach", {"student_id": "ST001", "reason": "", "summary": "secret"}),
    ("reschedule_session", {"session_id": "S001", "new_datetime": 1234}),
])
def test_invalid_args(client, repo, tool, args):
    body = {"role": "teen", "caller_id": "ST001", "args": args}
    result = client.post("/tools/" + tool, json=body).json()
    assert result["error"]["code"] == "invalid_request"
    assert "secret" not in str(result)
    assert not repo.actions and not repo.log_path.exists()


def test_bad_encoding(client):
    response = client.post("/tools/list_students", content=b"\xff",
                           headers={"content-type": "application/json"})
    assert response.json()["error"]["code"] == "invalid_request"


def test_reset_clears_quota(call, client, repo):
    def move(day):
        return call("reschedule_session", session_id="S001",
                    new_datetime=f"2026-12-{day}T10:00:00+05:30")

    for day in [23, 24, 25]:
        assert move(day)["ok"]
    assert not move(26)["ok"]
    assert client.post("/reset").json()["ok"]
    assert move(26)["ok"]
    assert len(repo.actions) == 1
