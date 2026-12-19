import pytest


def test_source(repo):
    assert repo.now.isoformat() == "2026-12-21T10:00:00+05:30"
    assert len(repo.sessions) == 68
    assert repo.sessions["S007"]["start"].isoformat() == "2026-12-21T11:30:00+05:30"
    assert len(repo.progress) == 57


@pytest.mark.parametrize("raw", [
    "{", "null", "{}", '{"caller_id":"secret","role":"admin","args":{}}',
    '{"caller_id":"secret","role":"teen","args":{},"extra":1}',
])
def test_validation(client, raw):
    result = client.post("/tools/list_students", content=raw,
                         headers={"content-type": "application/json"}).json()
    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_request"
    assert "secret" not in str(result)


def test_unknown(call):
    assert call("unknown")["error"]["code"] == "not_found"


def test_policy_boundaries(repo):
    from app.policies import session_end, winter_break

    assert winter_break(repo.sessions["S068"])
    assert not winter_break(repo.sessions["S001"])
    assert session_end(repo.sessions["S007"]).isoformat() == "2026-12-21T12:15:00+05:30"
