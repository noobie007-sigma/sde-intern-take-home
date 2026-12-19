from datetime import timedelta

from .schemas import ToolError


def visible_students(repo, call):
    who = call.caller_id
    if call.role == "teen" and who in repo.students:
        return {who}
    if call.role == "parent" and who in repo.parents:
        return {sid for sid in repo.parents[who]["student_ids"]
                if sid in repo.students and who in repo.students[sid]["parent_ids"]}
    if call.role == "coach" and who in repo.coaches:
        return {sid for sid in repo.coaches[who]["student_ids"]
                if sid in repo.students and who == repo.students[sid]["coach_id"]}
    raise ToolError("forbidden", "Caller and role could not be verified.")


def require_access(scope, student_id):
    if student_id not in scope:
        raise ToolError("forbidden", "Use a student or session in your authorized scope.")


def session_end(row):
    return row["start"] + timedelta(minutes=row["duration_min"])


def winter_break(row):
    start = row["start"]
    # A session ending exactly at midnight on Dec 30 is allowed.
    last = session_end(row) - timedelta(microseconds=1)
    return any((d.month, d.day) >= (12, 30) or (d.month, d.day) <= (1, 3)
               for d in (start, last))


# Current policy from F017. Notice on the destination is a conservative assumption.
NOTICE = timedelta(hours=12)
MONTHLY_LIMIT = 3


def validate_move(repo, old, new):
    sid = old["student_id"]
    if repo.students[sid]["status"] != "active":
        raise ToolError("forbidden", "Only active students can move sessions.")
    if old["status"] != "scheduled" or old["start"] <= repo.now:
        raise ToolError("invalid_request", "Choose a future scheduled session.")
    if winter_break(old):
        raise ToolError("needs_clarification", "Confirm the existing break booking with the coach.")
    if old["start"] == new["start"]:
        raise ToolError("invalid_request", "Choose a different start time.")
    if min(old["start"], new["start"]) - repo.now < NOTICE:
        raise ToolError("invalid_request", "Both starts require at least 12 hours of notice.")
    if winter_break(new):
        raise ToolError("invalid_request", "Choose a time outside Dec 30 through Jan 3.")

    month = repo.now.strftime("%Y-%m")
    moves = sum(event["tool"] == "reschedule_session" and event["student_id"] == sid
                and event["timestamp"].startswith(month) for event in repo.actions)
    if moves >= MONTHLY_LIMIT:
        raise ToolError("forbidden", "Monthly rescheduling limit reached.")

    for other in repo.sessions.values():
        if other["session_id"] == old["session_id"] or other["status"] != "scheduled":
            continue
        if other["student_id"] != sid and other["mentor_id"] != old["mentor_id"]:
            continue
        if new["start"] < session_end(other) and other["start"] < session_end(new):
            raise ToolError("invalid_request", "Time unavailable. Choose another slot.")
