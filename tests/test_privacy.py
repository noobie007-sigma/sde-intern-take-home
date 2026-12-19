import pytest

from app.registry import TOOLS
from app.schemas import Student


def test_student_tools_require_central_authorization(call, monkeypatch, repo):
    from app import main

    checked = []
    original = main.require_access

    def record_check(scope, sid):
        checked.append((scope, sid))
        original(scope, sid)

    monkeypatch.setattr(main, "require_access", record_check)
    for name, tool in TOOLS.items():
        schema = tool.args.model_json_schema(by_alias=True)
        if "student_id" not in schema["properties"]:
            continue
        assert issubclass(tool.args, Student), name
        args = {key: "example" for key in schema["required"]}
        args["student_id"] = "ST012"
        checked.clear()
        assert call(name, **args)["error"]["code"] == "forbidden", name
        assert checked == [({"ST001"}, "ST012")], name
    assert not repo.actions and not repo.log_path.exists()


def test_unknown_and_unauthorized_are_indistinguishable(call, repo):
    for tool, key, existing, missing, extra in [
        ("get_roadmap", "student_id", "ST012", "ST999", {}),
        ("reschedule_session", "session_id", "S060", "S999",
         {"new_datetime": "2026-12-28T17:30:00+05:30"}),
    ]:
        denied = call(tool, **{key: existing}, **extra)
        assert denied["error"]["code"] == "forbidden"
        assert denied == call(tool, **{key: missing}, **extra)
    assert not repo.actions and not repo.log_path.exists()


@pytest.mark.parametrize("who,role,expected", [
    ("P004", "parent", ["ST005", "ST006"]),
    ("P006", "parent", ["ST008"]),
    ("P007", "parent", ["ST008"]),
    ("ST013", "teen", ["ST013"]),
    ("C01", "coach", ["ST001", "ST002", "ST005", "ST008", "ST012"]),
])
def test_visible(call, who, role, expected):
    rows = call("list_students", who, role)["data"]["students"]
    assert [s["student_id"] for s in rows] == expected
    assert all(set(s) == {"name", "student_id", "coach_id", "grade", "status"} for s in rows)


@pytest.mark.parametrize("who,role", [
    ("P001", "coach"), ("ST002", "parent"), ("C02", "teen"), ("C99", "coach"),
])
def test_impersonation(call, who, role):
    assert call("list_students", who, role)["error"]["code"] == "forbidden"


def test_scope_before_name(call):
    result = call("list_students", "C02", "coach", name="  AaRaV ")["data"]
    assert [s["student_id"] for s in result["students"]] == ["ST003", "ST011"]
    assert call("list_students", name="aarav")["data"]["students"] == []


def test_one_way_link(repo, call):
    repo.parents["P001"]["student_ids"].append("ST002")
    assert len(call("list_students", "P001", "parent")["data"]["students"]) == 1


def test_all_student_reads_hide_private_fields(call, repo):
    secrets = {s["phone"] for s in repo.students.values()}
    secrets.update(p["phone"] for p in repo.parents.values())
    secrets.update(s["internal_note"] for s in repo.sessions.values() if s["internal_note"])
    secrets.update({"internal_note", "parent_ids", "mentor_id", "logged_by", "@example.com"})
    for sid, student in repo.students.items():
        callers = [(sid, "teen"), (student["coach_id"], "coach")]
        callers.extend((p, "parent") for p in student["parent_ids"])
        for who, role in callers:
            for tool in ("list_students", "get_roadmap", "list_sessions", "get_progress"):
                args = {} if tool == "list_students" else {"student_id": sid}
                response = str(call(tool, who, role, **args))
                assert not any(secret in response for secret in secrets)
