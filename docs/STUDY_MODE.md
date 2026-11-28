# Study mode (owner request, 22 Nov 2026 15:30)

Goal: when the learner decides to study, everything that is not the lesson goes away, the session is timed, focus is
watched, and the session (time, how far, how focused) goes to the Engagement Centre where the tutor reads it.

## Flow

1. **Study** button (top bar, every module page). Opens the *ready* screen: the page behind blurs and darkens; one
   card shows the unit to study (the current unit, else the dashboard's next step), its topics (sections), the goal it
   feeds with its date, the session length (from the learner's "study session" preference, 15/25/45 to change),
   and two switches: *Silence notifications* (computer Do Not Disturb, where supported) and *Full screen*.
   Buttons: **Start** and **Not now**.
2. **Start**: opens the unit if needed, enters full screen, turns on Do Not Disturb, and switches the page to the
   study layout: both sidebars and the top bar are hidden; a small floating pill at the top shows the timer (active
   time / planned), progress through the unit (sections reached), Tutor, Pause and End. Figures stay compact.
3. **Watching focus**: any mouse move, key, scroll, touch or typing counts as activity. After 2 minutes without
   any, or after 60 seconds away from the window, the timer stops and the *check* screen appears (blur, dark, one
   card): "Continue studying? You are N sections from finishing <unit> (goal: <goal>, due <date>)". It counts down
   60 seconds. **Continue** resumes; **End session** ends it; no answer ends it as a *low focus* session.
4. **Planned time reached**: the pill says so and offers End or Keep going (no interruption).
5. **End**: a summary card (time studied, sections reached, pauses, focus) and the session is saved as an
   engagement event `study`. The tutor's learner summary includes recent sessions, and the Engagement Centre lists
   them.

## Pieces

| Piece | Where |
|---|---|
| Session logic (pure: phases, timer, idle, progress, report, focus rating) | `web/src/study/session.ts` (+ tests) |
| Store, activity and page watchers, study layout switch | `web/src/study/useStudy.ts` |
| Ready, check, summary screens and the floating pill | `web/src/study/StudyLayer.tsx`, `study.css` |
| Study button in the top bar | `web/src/module/ModuleShell.tsx` |
| Compact figures with a visible Bigger / Smaller toggle (everywhere, not only in study mode) | `web/src/unit/UnitPage.tsx`, `styles/app.css` |
| Event kind `study`, sessions list, summary for the tutor, timeline text | `backend/learnanything/engagement/` |
| `GET /api/spaces/{id}/engagement/study` | `backend/learnanything/api/engagement.py` |
| Computer Do Not Disturb: `POST /api/system/focus {on}` | `backend/learnanything/core/focus.py`, `api/focus.py` |
| Study sessions card | `web/src/engagement/EngagementCentre.tsx` |

## Do Not Disturb, per system

A web page cannot silence the computer, so the local server does it with fixed commands (no learner text reaches a
command):

- **macOS**: Focus has no command line; the app runs two Shortcuts the learner makes once, named
  `Learn Anything Focus On` (action *Set Focus: Do Not Disturb, On*) and `Learn Anything Focus Off` (*Turn Off*),
  with `shortcuts run`. Until they exist the ready screen shows a one-line hint.
- **Linux (GNOME)**: `gsettings set org.gnome.desktop.notifications show-banners false` (true to undo).
- **Windows**: not supported from the app (Focus assist has no public command); the ready screen says so.

Full screen (browser API) works everywhere and hides other windows' clutter.

## Session record (event payload, plain values only)

`unitId, unitTitle, plannedMin, activeSec, wallSec, idleSec, pauses, awaySec, sectionsReached, sectionsTotal,
stepsSeen, stepsTotal, furthest, goal, focus (good|ok|low), endedBy (learner|idle|left)`.
Focus: short under 2 minutes active; low when ended by idle or active under 60% of wall time; ok under 85% or when stopped before half the planned time; otherwise good.

## Status (22 Nov 15:50, stopped at the owner's credit limit)

- DONE backend (tests `backend/tests/test_study.py` 10 OK, engagement tests OK, stylecheck 0): event kind `study`,
  `engagement/study.py` (studySessions, studySummary, sessionLine), tutor summary line (profileSummary puts it first),
  timeline sentence, `GET /api/spaces/{id}/engagement/study`, `core/focus.py` + `api/focus.py`
  (`POST /api/system/focus {on}` returns ok, supported, os, setup), area registered in `app.py`.
  The full backend suite was not rerun (it takes over 10 minutes); run `bash tools/check_all.sh`.
- DONE frontend (22 Nov 16:10): `web/src/study/StudyLayer.tsx` (ready, focus check, summary, floating pill, activity
  and away watchers, progress from [data-current], report POST as event `study`, Do Not Disturb on/off, full
  screen), `study/session.ts` (+ tests), `study/study.css`, `unit/FigSize.tsx` ("Bigger figure" on every figure;
  figures 7fr/4fr by default, 1fr/1fr when big, remembered), Study button in the top bar (ModuleShell). vitest 395
  OK, tsc OK; checked live in mock mode (ready, study layout, summary).
- Left: a Study sessions card in the Engagement Centre using `GET /engagement/study` (sessions already appear in its
  timeline); tune IDLE_SEC/AWAY_SEC/ASK_SEC in study/session.ts after real use; run `bash tools/check_all.sh`.
- A unit can be studied only when it is ready and every section is written (studyReady); otherwise the gate says "Being written" and the ready card offers a finished unit.
