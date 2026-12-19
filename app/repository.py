import json
import os
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def index(name, key):
    rows = {}
    for row in load(name):
        if rows.setdefault(row[key], row) != row:
            raise ValueError(f"Conflicting IDs in {name}")
    return rows


class Repository:
    def __init__(self, log_path=ROOT / "actions_log.jsonl"):
        self.lock = Lock()
        self.log_path = log_path
        meta = load("meta")
        self.zone = ZoneInfo(meta["timezone"])
        self.now = datetime.fromisoformat(meta["now"]).astimezone(self.zone)
        self.students = index("students", "student_id")
        self.parents = index("parents", "parent_id")
        self.coaches = index("coaches", "coach_id")
        self.roadmaps = index("roadmaps", "student_id")
        self.faqs = index("faqs", "faq_id").values()
        self.progress = list(index("progress_logs", "log_id").values())
        for row in self.progress:
            sid = row["student_id"].upper()
            if sid not in self.students:
                raise ValueError("Unrecognized progress owner")
            row["student_id"] = sid
            fmt = "%d/%m/%Y" if "/" in row["date"] else "%Y-%m-%d"
            row["date"] = datetime.strptime(row["date"], fmt).date().isoformat()
        self.progress.sort(key=lambda r: (r["date"], r["log_id"]))
        self.sessions = index("sessions", "session_id")
        for row in self.sessions.values():
            row["start"] = datetime.fromisoformat(row["start"]).astimezone(self.zone)
        # Original sessions are never edited. Moves replace individual rows.
        self._original_sessions = self.sessions.copy()
        self.actions = []

    def reset(self):
        """Only sessions and action history change during service operation."""
        self.log_path.write_bytes(b"")
        self.sessions = self._original_sessions.copy()
        self.actions.clear()

    def commit(self, call, tool, details, session=None):
        """Called under the request lock. Publish only after a full log write."""
        event = {"timestamp": self.now.isoformat(), "caller_id": call.caller_id,
                 "role": call.role, "tool": tool, **details}
        line = (json.dumps(event) + "\n").encode("utf-8")
        offset = None
        try:
            with self.log_path.open("ab", buffering=0) as log:
                offset = log.tell()
                if log.write(line) != len(line):
                    raise OSError("Incomplete action write")
        except OSError:
            # Close itself can fail. Restore by path under the same single-writer lock.
            if offset is not None:
                with suppress(OSError):
                    os.truncate(self.log_path, offset)
            raise
        self.actions.append(event)
        if session is not None:
            self.sessions[session["session_id"]] = session
