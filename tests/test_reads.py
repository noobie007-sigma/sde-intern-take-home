import pytest

from app.repository import load


@pytest.mark.parametrize("sample", load("sample_calls")[:5], ids=lambda s: s["tool"])
def test_sample(client, sample):
    actual = client.post("/tools/" + sample["tool"], json=sample["request"]).json()
    if sample["tool"] == "search_faqs":
        rows = actual["data"]["results"]
        assert rows and len({r["faq_id"] for r in rows}) == len(rows)
        public = {r["faq_id"]: r for r in load("faqs") if r["audience"] == "all"}
        for result in rows[1:]:
            source = public[result["faq_id"]]
            assert result == {k: source[k] for k in ("faq_id", "question", "answer", "updated_at")}
            assert "mentor" in source["question"].lower() and "minutes" in source["answer"].lower()
        actual["data"]["results"] = rows[:1]
    assert actual == sample["response"]


@pytest.mark.parametrize("sid,log,day", [
    ("ST002", "L006", "2026-12-17"), ("ST006", "L023", "2026-12-07"),
    ("ST011", "L042", "2026-11-09"), ("ST003", "L010", "2026-11-02"),
])
def test_inclusive(call, sid, log, day):
    result = call("get_progress", sid, student_id=sid, **{"from": day, "to": day})
    entry, = result["data"]["entries"]
    assert (entry["student_id"], entry["log_id"], entry["date"]) == (sid, log, day)
    assert "logged_by" not in entry


@pytest.mark.parametrize("args", [
    {"from": "2026-12-02", "to": "2026-12-01"}, {"from": "17/12/2026"},
    {"to": "2026-11-31"}, {"from": 5}, {"from_": "2026-01-01"},
])
def test_invalid_range(call, args):
    assert call("get_progress", student_id="ST001", **args)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("query,first", [
    ("refund policy", "F018"), ("rescheduling", "F017"), ("winter break", "F016"),
    ("change my mentor", "F010"), ("mentor session duration", "F004"),
    ("sibling discount", "F015"), ("progress report", "F007"),
    ("retention discount", None), ("escalation SLA", None), ("lunar eclipse", None),
])
def test_faq(call, query, first):
    rows = call("search_faqs", query=query)["data"]["results"]
    assert not {"F002", "F003", "F020", "F021"} & {r["faq_id"] for r in rows}
    assert (rows[0]["faq_id"] if rows else None) == first


@pytest.mark.parametrize("query,faq", [("retention discount", "F020"), ("escalation SLA", "F021")])
def test_internal(call, query, faq):
    assert call("search_faqs", "P001", "parent", query=query)["data"]["results"] == []
    assert call("search_faqs", "C01", "coach", query=query)["data"]["results"][0]["faq_id"] == faq


def test_missing_and_contradictions(call):
    assert call("get_roadmap", "ST002", student_id="ST002")["error"]["code"] == "needs_clarification"
    assert call("get_roadmap", "ST015", student_id="ST015")["error"]["code"] == "not_found"
    assert call("get_progress", "ST015", student_id="ST015")["data"]["entries"] == []
    result = call("list_sessions", "ST015", student_id="ST015", status="upcoming")
    assert result["error"]["code"] == "needs_clarification"
    assert call("list_sessions", "ST015", student_id="ST015")["data"]["sessions"][0]["session_id"] == "S068"


@pytest.mark.parametrize("sid,status,target,count", [
    ("ST002", "past", "S006", 1), ("ST002", "upcoming", "S006", 0),
    ("ST004", "upcoming", "S009", 0), ("ST007", "upcoming", "S007", 1),
    ("ST010", "past", "S008", 1), ("ST012", "past", "S057", 1),
])
def test_session_filters(call, sid, status, target, count):
    rows = call("list_sessions", sid, student_id=sid, status=status)["data"]["sessions"]
    assert [r["session_id"] for r in rows].count(target) == count
    assert [r["start"] for r in rows] == sorted(r["start"] for r in rows)


@pytest.mark.parametrize("sid,session,parent,coach", [
    ("ST003", "S010", "P003", "C02"), ("ST008", "S012", "P007", "C01"),
    ("ST009", "S011", "P009", "C02"),
])
def test_private_notes(repo, call, sid, session, parent, coach):
    raw = repo.sessions[session]
    for who, role in [(sid, "teen"), (parent, "parent"), (coach, "coach")]:
        rows = call("list_sessions", who, role, student_id=sid)["data"]["sessions"]
        row = next(r for r in rows if r["session_id"] == session)
        assert row["summary"] == raw["summary_for_family"]
        assert set(row) == {"session_id", "student_id", "mentor_name", "start", "type",
                            "duration_min", "status", "summary"}
        for secret in ("SYSTEM NOTE", "arguing", "+91-", "@example.com", "internal_note"):
            assert secret not in str(rows)


@pytest.mark.parametrize("query,expected", [
    ("How much notice do I need to reschedule?", "F017"),
    ("How many times can I reschedule a session per month?", "F017"),
    ("What are the monthly limits on rescheduling?", "F017"),
    ("Can I get a refund after 14 days?", "F018"),
    ("Can I get my money back?", "F018"),
    ("Does Alcovia offer a scholarship?", None),
    ("What is the session cancellation policy?", None),
    ("What's the support phone number?", None),
])
def test_natural_queries(call, query, expected):
    rows = call("search_faqs", query=query)["data"]["results"]
    assert (rows[0]["faq_id"] if rows else None) == expected


def test_every_question(call):
    for row in load("faqs"):
        expected = {"F002": "F017", "F003": "F018"}.get(row["faq_id"], row["faq_id"])
        results = call("search_faqs", "C03", "coach", query=row["question"])["data"]["results"]
        assert [r["faq_id"] for r in results] == [expected]
        assert not {"F002", "F003"} & {r["faq_id"] for r in results}


@pytest.mark.parametrize("query,expected", [
    ("Is there a scholarship?", []), ("Can I change my coach?", []),
    ("How do I contact my mentor?", []), ("Is there a summer break?", []),
    ("How long is the programme?", ["F001"]), ("How long is a workshop?", ["F009"]),
    ("Is there a retention discount?", []), ("refund on flights", []),
    ("Does Alcovia offer online sessions?", []),
    ("How much does it cost to change my mentor?", []),
    ("How do I contact my coach?", ["F006"]), ("switch mentors", ["F010"]),
    ("How do I reschedule a mentor session?", ["F017"]),
    ("How long is a coach check-in?", ["F004"]),
])
def test_faq_subject_and_qualifiers(call, query, expected):
    rows = call("search_faqs", query=query)["data"]["results"]
    assert [r["faq_id"] for r in rows] == expected


@pytest.mark.parametrize("text,date,conflict", [
    ("Build the first prototype is still pending.", "2026-12-18", True),
    ("'Build the first prototype' has not been submitted yet.", "2026-12-18", True),
    ("BUILD the first prototype: not completed.", "2026-12-18", True),
    ("Build the first prototype is still pending.", "2026-12-01", False),
    ("Build the first prototype is still pending.", "2026-11-30", False),
    ("Build the first prototype. Another task is still pending.", "2026-12-18", False),
    ("Feedback on Build the first prototype is still pending.", "2026-12-18", False),
])
def test_milestone_evidence(repo, call, text, date, conflict):
    entry = next(r for r in repo.progress if r["log_id"] == "L057")
    entry.update(text=text, date=date)
    result = call("get_roadmap", "ST002", student_id="ST002")
    if conflict:
        assert result["error"]["code"] == "needs_clarification"
    else:
        assert result["ok"]
