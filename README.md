# Alcovia tool service

Eight local FastAPI tools for the [take-home assignment](ASSIGNMENT.md). From the repository root with a Python 3.12 virtual environment active, install once with `python -m pip install -r requirements.txt`. Start one worker with

```sh
python -m uvicorn app.main:app
```

Run `python -m pytest -q` separately. Tests replay [all eight examples](data/sample_calls.json) with isolated repositories and temporary logs.

## Using the service

- Documentation is disabled by default. Set `ALCOVIA_ENABLE_DOCS=true` before startup to enable Swagger UI at `/docs` and OpenAPI at `/openapi.json`. Only lowercase `true` enables them.
- `GET /tools` at `http://127.0.0.1:8000` lists names, descriptions and argument schemas under `parameters`. Send `caller_id`, `role` and `args` to `POST /tools/{tool_name}`. Check `ok` even on HTTP 200.
- The app supplies authenticated identity. Teens access themselves, parents their linked children and coaches their assignments. Both sides of a link must agree. All roles get the sample fields only. Session summaries come solely from family summaries. Private notes, including the instructions in S010, never reach callers.
- Unknown and inaccessible student or session IDs both give `forbidden` to hide whether they exist. A missing roadmap within scope gives `not_found`.
- Run locally. Unauthenticated `POST /reset` clears changes and `actions_log.jsonl`. Keep this log private because it contains submitted text. A lock serializes actions and reset. Failed appends use best-effort rollback. Restarting drops memory, including quotas, and retains the log without replay.

## Data findings and assumptions

- Only `meta.json` supplies time (Dec 21, 2026, 10 AM IST). Normalize UTC starts, day-first dates and L010's student ID in memory. Trim names and search case-insensitively within scope. C02 sees both Aaravs. ST015 lacks a roadmap and has empty progress.
- L057 disputes a completed ST002 milestone. Flag only newer statements directly pairing a completed milestone's full title with explicit pending, unsubmitted or incomplete wording. Ask for clarification and preserve recorded statuses.
- Collapse duplicate S057. Classify S006 as past by time while preserving its recorded status. Upcoming requires a future scheduled start, excluding cancelled S009. Unfiltered lists show recorded bookings. S068 falls in winter break, so upcoming and move requests require clarification.
- Filter FAQ audience first (F020/F021 are coach-only). For identical questions use the latest version, F017 and F018 over F002 and F003. Keyword matching can miss paraphrases. No meaningful match yields an empty list.
- All scoped roles may act. Paused students retain reads, escalation and feedback. F017 requires 12 hours before the original start. As a precaution require the same lead time for the replacement. Count each successful move against three per student per IST calendar month of action, shared across callers. Check student and mentor intervals, allowing adjacent sessions. Block Dec 30 through Jan 3 inclusive (F016). No other availability calendar is supplied.
