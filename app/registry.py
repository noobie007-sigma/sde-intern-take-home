from dataclasses import dataclass
from typing import Callable

from . import schemas, tools


@dataclass(frozen=True)
class Tool:
    args: type[schemas.Strict]
    handler: Callable
    description: str


TOOLS = {
    "list_students": Tool(schemas.Students, tools.list_students,
        "Find accessible students by optional case-insensitive partial name. "
        "Ask which student when multiple match. Never guess an ID."),
    "get_roadmap": Tool(schemas.Student, tools.get_roadmap,
        "Read goals and milestones for one accessible student. If records disagree, "
        "ask the coach to confirm before claiming completion."),
    "list_sessions": Tool(schemas.Sessions, tools.list_sessions,
        "List sessions in time order. Use upcoming for future scheduled bookings, past for "
        "history. Omit status for raw booking history including cancellations and possible "
        "break conflicts. Confirm conflicts with a coach."),
    "get_progress": Tool(schemas.Progress, tools.get_progress,
        "Read progress in date order. Optional from and to are inclusive YYYY-MM-DD dates. "
        "Empty results mean no recorded entries in range."),
    "search_faqs": Tool(schemas.Search, tools.search_faqs,
        "Search current program policies by question or keywords. Internal entries are "
        "coach-only. If empty, rephrase or ask for help without guessing an answer."),
    "reschedule_session": Tool(schemas.Move, tools.reschedule_session,
        "Move a confirmed future session for an active student. Use the session ID and "
        "an ISO time with offset. Both starts need 12 hours notice. Three moves per "
        "student shared across callers per IST calendar month of action. Avoid overlaps "
        "and Dec 30 through Jan 3 inclusive (IST). Ask before retrying."),
    "escalate_to_coach": Tool(schemas.Escalation, tools.escalate_to_coach,
        "Create a task for the assigned coach. Use a short reason and a factual summary "
        "for issues needing human help. No message is sent. Do not repeat on success."),
    "log_feedback": Tool(schemas.Feedback, tools.log_feedback,
        "Record feedback or a complaint for one authorized student. Pass the user's "
        "text. No notification or coach task is created. Do not repeat on success."),
}
