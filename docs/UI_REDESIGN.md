# App-wide UI redesign (22 Nov 2026, owner request: "redesign the entire app; don't delete, only rearrange")

Follows the module dashboard refactor (`docs/DASHBOARD_UX.md`). Nothing was removed except repeated chat notes in the
tutor. Every feature, route, button and id the tests and the Study Hub port rely on is kept.

## Principles

1. One accent action per view. The terracotta fill (`--blue`) is kept for the next learning step and for submit
   buttons; read-aloud, video, share and similar tools are quiet neutral pills or ghost buttons.
2. Chrome recedes, reading stands out: top bar buttons are borderless with icons and show state with a fill.
3. Group by purpose, then by frequency: the sidebar is Learn → Units → Goals → This module → Learn Anything.
4. Say it once: pages built around one panel (Tools, Engagement, Installs, Import) no longer repeat their heading and
   description inside the panel (the inner heading stays for screen readers).
5. Progressive disclosure: tutor suggestions fold away once a conversation starts; privacy settings on Home sit in a
   disclosure row.

## Changes by area

| Area | Before | After | File |
|---|---|---|---|
| Top bar (modules) | Search + four equal bordered buttons | Search pill; "Page tools" group (Read aloud, Display) and "Panels" group (Tutor, Creator) split by a hairline; line icons; pressed/expanded state filled | `module/ModuleShell.tsx`, `styles/app.css` |
| Top bar (app pages) | Wordmark and Display only; each page built its own bar | Shared `AppTop`: wordmark, crumb, Modules / Import / Installs links with current state, Display | `module/AppTop.tsx`, `App.tsx`, `module/Home.tsx` |
| Sidebar | "Start here" mixed learning pages, settings-like pages and the app-wide Installs | Learn (Dashboard, My learning, Concept map, Materials) · Units · Goals · This module (Tools, Engagement) · Learn Anything (All modules, other modules, Installs). A page's "On this page" sub-list shows only when it has two or more sections | `module/ModuleShell.tsx` |
| Home | Create form first, modules second, a bare "Privacy and research" section | Returning learners see "Continue learning" first, a first visit sees the form first; privacy in a disclosure row; Listen is a small pill | `module/Home.tsx` |
| Read aloud (all pages) | Large terracotta "Listen to …" buttons competing with real actions | Neutral pill, pressed state filled | `styles/app.css` |
| Unit steps | Level tag then three bordered accent buttons (Listen, Ask, Video) above every step title | One row: level tag left, Listen · Ask · Video as quiet ghost buttons right, slightly muted until the step is hovered or focused (always full on touch) | `unit/UnitPage.tsx`, `styles/app.css` |
| Tutor | A permanent disclaimer line; "Compare is on/off" posted into the chat each toggle; "Now about …" markers stacked; nine suggestion buttons in two styles always open | Disclaimer moved into the empty state; Compare explained in one persistent line only while on; consecutive context markers replace each other; chips and tool buttons share one style and fold behind "Suggestions" once you have asked something | `tutor/ChatView.tsx`, `tutor/Dock.tsx` |
| Tools, Engagement, Installs, Import pages | h1 + lead, then the panel's own h2 + description | Page head only; panel headings visually hidden; nested `<main>` elements are now `<section>` | `module/ToolsRoute.tsx`, `module/EngagementRoute.tsx`, `engagement/EngagementCentre.tsx`, `sharing/ImportPage.tsx` |

## Copy pass ("make every word earn its place")

Every page lead, help paragraph, empty state and hint was cut to what a learner needs to act. Rules used: say what it
is or what to do, not how it works inside; no repeating what the heading or a button already says; one sentence where
two were used; technical detail stays only where it prevents a mistake (keyboard hints, destructive confirmations).
Examples: Home lead 47 → 24 words; tutor empty state 52 → 11; background improver 70 → 26; My learning lead 34 → 11;
dashboard disclosure hints removed. Tests that asserted old copy were updated (ExplainCheck "Add a sentence or two").

## Verification (cloud copy, mock mode)

tsc clean; vitest 393 of 393 (after the copy pass too); `vite build` OK; `npm run check:layout` 0 findings. Playwright: no horizontal overflow on
Home, dashboard, unit, My learning, concept map and Installs at 360 and 1280 px in the default, low-vision, hc-dark and
easy presets; tutor suggestions fold after the first question and reopen by keyboard; no page errors.

## Left

- Concept map, My learning, goal and materials pages were restyled only through the shared rules (quiet Listen,
  top bar, sidebar); their own layouts were already reasonable.
- The tutor offers "Draw it" (chip) and "Draw a diagram" (tool) side by side; they call different back ends, so both
  are kept. Consider merging them into one entry with a choice.

## Focus pass (owner feedback, 22 Nov 15:00): show what is needed now

| Request | Change | File |
|---|---|---|
| Explain it back left text readable | Blur now reaches blocks inside `display: contents` wrappers (a filter on such a wrapper does nothing) | `unit/ExplainCheckPanel.tsx` |
| Read-aloud controls in every card | Inline bars hidden; one mini player floats at the bottom only while something is read | `module/ModuleShell.tsx`, `module/AppTop.tsx`, `styles/app.css` |
| Too much at once | The step you are reading (`data-current`, set by `unit/currentStep.ts`) keeps its tools; other steps' Listen/Ask/Video and rating rows fade until hovered or focused. Difficulty legend removed (the tags explain themselves) | `unit/UnitPage.tsx` |
| Hide secondary sections | My learning: struggles, mastery, not started, explanations, coach and "How this works" are disclosure rows with counts (opened by `#struggles` links). Concept map: key, materials graph and list collapsed | `module/Learning.tsx`, `module/ConceptMap.tsx` |
| Feedback must be visible | "Helpful?" label, larger round thumbs, a wiggle and glow as each comes into view (scroll-driven, Chromium), a pop when pressed | `kit/Feedback.tsx`, `styles/app.css` |
| Sidebar too full | Section dots only while a unit is being written; Goals and Other modules are collapsible groups with counts | `module/ModuleShell.tsx` |
| Menu button did nothing | On wide screens it hides or shows the sidebar (remembered); on narrow screens it opens the drawer | `module/ModuleShell.tsx` |
| Wasted space | Unit pages centred at 74rem; sections without a figure use a centred 48rem reading column; KPIs fit on one row | `styles/app.css` |
| Blur behind pop-ups | Page blurs behind the expanded tutor, the Creator drawer and dialogs | `styles/app.css` |
| Concept map distractions | Goal lines hidden until a goal or concept is selected; other lines fade when one is lit; count line shortened | `styles/app.css`, `module/ConceptMap.tsx` |
| Tutor model names | Personas instead of names: Fast, Balanced, Thoughtful, Deep-thinking, Coding, Quick-check and distilled specialist tutors, each with the memory it needs (chip icon) and what it is for. Models tab is cards with a score bar; specialist tutors can be installed from it; the formula is behind "How scores work". Memory tab: intro removed, search and tools only when there are memories | `tutor/personas.ts`, `tutor/Dock.tsx`, `tutor/ModelsView.tsx`, `tutor/MemoryView.tsx` |

## Home pass (22 Nov 15:35)

Compact module cards (two-line summary, progress, Share and Delete on each card; the whole card opens the module). The question box holds its own toolbar (Attach files, Next: learning style, Create module); level, code and deadline sit in one quiet row under it; the long file-type list moved into the Attach tooltip. Learning style: two columns of segmented choices with the chosen option explained in one line, the session slider and a one-line preview.

## Create flow (22 Nov 16:00)

Step 1 (what to learn) has one primary button, "Next: learning style"; Enter or Cmd+Enter also moves on. The course can only be created from step 2 with the button "Create course". Each step slides in (0.28 s, none with reduced motion).

## Installs and errors (22 Nov 16:25)

Installs: summary chips (system, memory, installed count), a Starter set card with Install all, kinds as segmented tabs (Voices, Models, Tools, Runtimes with installed/total), each kind a grid of compact cards (name with a check when installed, two-line summary, size, Install button); not installed first. Failed module build: a red-tinted card with a plain title (for example "The local AI isn't running"), the fix in one line, Try again (POST /api/modules/{id}/retry) and Installs or Ask the Creator; the raw error sits under Details.

## Study gate and figure layout (22 Nov 16:40)

Outside study mode a unit page shows its head clearly and the lesson blurred, with a dark bottom card "This unit opens in study mode" and Start studying. In study mode only Pause and End remain (bottom-right pill); links to other pages do nothing; pager, tutor panel and Creator are hidden. Figures: a 15rem thumbnail column (the panel at 55% zoom) beside a wide lesson; Bigger figure switches every section to a 1:1 split (remembered).

## Engagement Centre (22 Nov 17:00)

Top: a "Do this now" card (cwbg) with the first revise, learn or fix suggestion, its reason and Start studying (opens study mode); beside it the week: minutes this week, day streak, last focus, seven bars coloured by the day's weakest focus (green good, terracotta fair, red low, grey too short), and a warning after three low-focus sessions. Below, folded rows: What to do next, Your learner profile (with corrections), History, Privacy and your data.
Next ideas (not built): concept knowledge map with evidence, deadline forecast and plan, what works for you, a two-line tutor review after each session.

## Reading layout and paging (22 Nov 17:25)

Unit pages read in one column (max 64rem). The side figure of a section is hidden; a "Show figure: <title>" chip at the top of the lesson opens it beside the text as a 1:1 split (Hide figure closes; the choice is remembered). In study mode the unit is paged: one section at a time with Previous, n/N, Next (Finish on the last page) in the bottom-right pill and the arrow keys; each page starts at the top with a short slide-in; the unit head shows only on page 1.

## Installs, tools and the download check (22 Nov 17:45)

Pressing Install (any card, voice cards included) or Install all first shows a small check: download size, measured speed, estimated time, battery level and estimated use (0.25% a minute on battery, rough), and one line of advice; green, amber (warn) or red (plug in first) tint; buttons Not now and Download (Download anyway when red). Results are cached 10 minutes. Install all then shows its own progress bar; Check again shows a spinner. The Tools page uses the same tabs (Ready, Not installed; opens on Not installed when something is missing) and a grid of compact cards.

## Visual pass (22 Nov 18:00)

Rule: show, do not tell. Mastery is a ring, not "You are at 53 percent"; models show "Fast tutor · G4b · needs 6 GB RAM"; Display presets are named swatches; the course file picker is a drop area. The module sidebar holds only the module (Learn, Units, Goals, This module); app pages are in the app top bar. The sidebar toggle is called Sidebar.

## Lesson layout and tutor in study mode (22 Nov 18:20)

Sections with a figure: text 3fr and a sticky figure 2fr (max 86rem); without a figure, one 60rem column. Bigger figure moves the figure full width above the text (the text keeps its width); Smaller figure returns. In study mode the tutor is a right-hand panel (no blur, the lesson makes room and hides side figures while it is open); clicking back in the lesson folds it to a slim vertical Tutor tab; Ask, a selection question or a click on the tab opens it again.
