import re


# Keep equivalent search terms together without fuzzy matching unrelated questions.
GROUPS = """
reschedule rescheduling reschedules rescheduled move moving postpone
month monthly
hour hours
day days
limit limits maximum
session sessions
refund refunds
mentor mentors
coach coaches
long duration length minutes
miss misses missed
change changing switch
contact reach
check checks
parent parents
workshop workshops
pause paused pausing
payment payments pay
discount discounts
escalation escalations escalate
application applications
privacy protected protect protection private
certificate certificates
programme program
student students
"""
ALIASES = {word: line.split()[0] for line in GROUPS.splitlines() for word in line.split()}
STOP = set("a an and are can do does for get how i in is it me my of on our please the to "
           "what when where which who with you your about tell policy rules much many times need per we "
           "there s may could would should be have has if after before alcovia".split())


def words(text):
    return re.findall(r"[a-z0-9]+", text.casefold().replace("money back", "refund"))


def terms(text):
    return {ALIASES.get(w, w) for w in words(text) if w not in STOP}


def matches(rows, role, query):
    latest = {}
    for row in rows:
        if row["audience"] != "all" and not (role == "coach" and row["audience"] == "internal"):
            continue
        key = tuple(words(row["question"]))
        if key not in latest or latest[key]["updated_at"] < row["updated_at"]:
            latest[key] = row

    query_key = tuple(words(query))
    if query_key in latest:
        return [latest[query_key]]
    wanted = terms(query)
    if not wanted:
        return []
    ranked = []
    for row in latest.values():
        question = terms(row["question"])
        common = question & wanted
        if not common:
            continue
        # A coach giving instructions isn't necessarily the person being changed or contacted.
        if wanted & {"change", "contact"} and (wanted & {"mentor", "coach"}) - question:
            continue
        evidence = question | terms(row["answer"])
        # The general rescheduling rule also applies to mentor sessions.
        if {"reschedule", "session"} <= question and "session" in wanted:
            evidence.add("mentor")
        if "up to" in row["answer"].casefold():
            evidence.add("limit")
        if re.search(r"\d+\s*(?:am|pm)\s+to\s+\d+\s*(?:am|pm)", row["answer"], re.I):
            evidence.add("long")
        if not wanted <= evidence:
            continue
        score = (len(common), len(common) / len(question))
        ranked.append((score, row))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [row for _, row in ranked]
