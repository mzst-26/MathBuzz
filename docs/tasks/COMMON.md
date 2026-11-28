# Common brief for v4 workstream agents

Project: /home/claude/learn-anything (Python venv `.venv`; backend in `backend/learnanything`, tests in
`backend/tests`, run with `cd backend && ../.venv/bin/python -m unittest discover -s tests -t tests -p "test_<yours>*.py"`;
web in `web/`: `npx tsc --noEmit`, `npx vitest run <your files>`).

1. Read `AGENTS.md`, the current plan (`docs/PLAN_V5.md` for v5, `docs/PLAN_V4.md` for v4) and your row in it, `docs/CODE_STYLE.md`, and the
   existing code you build on. Shared helpers: `core/schema.py` (validate), `ai/router.py` (`askJson`, `askText`,
   `modelFor`), `tests/testing.py` (app and client builders), fake model replies in `ai/fake/` (add a `responders`
   file for your new roles: `ai/fake/<yourarea>.py`, registered by the coordinator).
2. Research only what your design needs (a few searches at most; credits are low). Write findings into your task
   file (or the research doc named in your row).
3. Test first, then implement. Unit tests plus at least one HTTP integration test. No network in tests.
4. Edit only the files your row owns. Anything needed elsewhere goes under "For the coordinator" in your task file
   with the exact change (file, function, code).
5. After each finished piece: update `docs/tasks/<id>.md` (Status, Done, In progress, Left, Test results, For the
   coordinator) and append one line to `WORKLOG.md` (`- 2026-11-22 HH:MM <id>: ...`), so work survives a stop.
6. Before reporting: your tests green, `python3 tools/stylecheck.py <your python files>` 0 violations, no file over
   500 lines, web `tsc` clean if you touched web. Final report: 10 lines at most.
7. If you get a rate-limit or credit message, or the coordinator asks you to stop: save your task file and WORKLOG
   line first, then stop.
