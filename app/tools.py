import re
from datetime import datetime
from uuid import uuid4

from .faq import matches
from .policies import require_access, validate_move, winter_break
from .schemas import ToolError


def fields(row, *keys):
    return {key: row[key] for key in keys}


def session_view(row):
    return {
        **fields(row, "session_id", "student_id", "type", "mentor_name", "duration_min", "status"),
        "start": row["start"].isoformat(),
        "summary": row["summary_for_family"] or None,
    }


def list_students(repo, call, args, scope):
    needle = (args.name or "").strip().casefold()
    students = []
    for sid in sorted(scope):
        row = repo.students[sid]
        if needle in row["name"].casefold():
            students.append({
                **fields(row, "student_id", "grade", "coach_id", "status"),
                "name": row["name"].strip(),
            })
    return {"students": students}


def explicitly_pending(title, text):
    """Only recognize a named milestone followed directly by a negative status."""
    name = " ".join(re.findall(r"\w+", title.casefold()))
    for clause in re.split(r"[.!?;\n]", text.casefold()):
        statement = " ".join(re.findall(r"\w+", clause))
        if re.fullmatch(re.escape(name) + r" (?:(?:is |was )?(?:still )?pending|"
                        r"(?:(?:has |was )?not (?:been )?(?:submitted|completed))(?: yet)?)",
                        statement):
            return True
    return False


def get_roadmap(repo, call, args, scope):
    plan = repo.roadmaps.get(args.student_id)
    if not plan:
        raise ToolError("not_found", "No roadmap has been recorded.")
    newer = [r["text"] for r in repo.progress
             if r["student_id"] == args.student_id and r["date"] > plan["updated_at"]]
    goals = []
    for goal in plan["goals"]:
        milestones = []
        for item in goal["milestones"]:
            if item["status"] == "done" and any(
                explicitly_pending(item["title"], text) for text in newer
            ):
                raise ToolError("needs_clarification",
                                "Roadmap and newer progress disagree. Confirm with the coach.")
            milestones.append(fields(item, "milestone_id", "title", "status", "due_date"))
        goals.append({**fields(goal, "goal_id", "title"), "milestones": milestones})
    return {**fields(plan, "student_id", "updated_at"), "goals": goals}


def list_sessions(repo, call, args, scope):
    rows = []
    for row in repo.sessions.values():
        if row["student_id"] != args.student_id:
            continue
        if args.status == "past" and row["start"] >= repo.now:
            continue
        if args.status == "upcoming":
            if row["start"] <= repo.now or row["status"] != "scheduled":
                continue
            if winter_break(row):
                raise ToolError("needs_clarification",
                                "A booking conflicts with winter break. Confirm with the coach.")
        rows.append(row)
    rows.sort(key=lambda r: (r["start"], r["session_id"]))
    return {"sessions": [session_view(row) for row in rows]}


def get_progress(repo, call, args, scope):
    return {"entries": [
        fields(row, "log_id", "student_id", "date", "text")
        for row in repo.progress
        if row["student_id"] == args.student_id
        and (not args.from_ or args.from_ <= row["date"])
        and (not args.to or row["date"] <= args.to)
    ]}


def search_faqs(repo, call, args, scope):
    return {"results": [fields(row, "faq_id", "question", "answer", "updated_at")
                        for row in matches(repo.faqs, call.role, args.query)]}


def reschedule_session(repo, call, args, scope):
    old = repo.sessions.get(args.session_id)
    require_access(scope, old["student_id"] if old else None)
    try:
        start = datetime.fromisoformat(args.new_datetime).astimezone(repo.zone)
        new = {**old, "start": start}
        validate_move(repo, old, new)
    except OverflowError:
        raise ToolError("invalid_request", "Time outside supported range.")
    details = {**fields(old, "student_id", "session_id"),
               "old_start": old["start"].isoformat(), "new_start": start.isoformat()}
    repo.commit(call, "reschedule_session", details, session=new)
    return {"session": session_view(new)}


def escalate_to_coach(repo, call, args, scope):
    coach = repo.students[args.student_id]["coach_id"]
    if coach not in repo.coaches or args.student_id not in repo.coaches[coach]["student_ids"]:
        raise ToolError("needs_clarification", "Confirm the coach assignment first.")
    task = {"task_id": f"T-{uuid4().hex}", "student_id": args.student_id,
            "coach_id": coach, "reason": args.reason}
    repo.commit(call, "escalate_to_coach", {**task, "summary": args.summary})
    return {"task": task}


def log_feedback(repo, call, args, scope):
    feedback = {"feedback_id": f"FB-{uuid4().hex}", "student_id": args.student_id}
    repo.commit(call, "log_feedback", {**feedback, "text": args.text})
    return {"feedback": feedback}
