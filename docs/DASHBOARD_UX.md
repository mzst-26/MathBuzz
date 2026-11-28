# Module dashboard: information architecture and design decisions (22 Nov 2026)

Owner request: "Refactor the existing dashboard using Apple-level design principles" (audit, decide, implement, verify).
Scope: the module dashboard (`/m/:id`). The shell (top bar, sidebar, rail), Home and the unit pages were audited but not
changed here: the shell is coordinator-owned and the v5 workstreams (U1 read-aloud controls, U2 installs) are editing it.

Files: `web/src/module/Dashboard.tsx` (view), `web/src/module/DashboardParts.tsx` (Disclosure, StatsStrip, BuildPanel,
GoalMatrix), `web/src/module/dashboard.css` (hub.css tokens only), test `web/src/module/__tests__/render.test.tsx`.

## Audit: what was wrong

- Four copies of the unit list on one screen: sidebar, build panel, goal matrix, unit cards.
- The accent colour was spent on "Listen to the introduction" (first big button) instead of the next learning step.
- The next step sat below a large build panel and four separate KPI boxes; it was easy to miss.
- Reference material (goal matrix), configuration (background improver, which polls every 4 s) and help text
  (how to use, how it adapts) were permanently expanded and took more than half the page.
- "Delete this module" sat inside the help panel, next to ordinary reading.

## Decision matrix

| Element | User purpose | Importance | Default | Pattern | Reason |
|---|---|---|---|---|---|
| Title, level, lead | Where am I | Primary | Full (lead clamped to 3 lines) | Page head | Orientation |
| Next step + CTA | What to do now | Primary | Full, the only accent button | Today card | One obvious next action |
| My learning link | Reviews and struggles | Primary when due | Shown only when something is due | Secondary button | No dead links when empty |
| Units studied, concepts mastered, reviews due, deadline | Status at a glance | Primary | Compact 2×2 strip beside the next step | Stats strip | Glanceable; "None set" / "Nothing due" told apart from 0 |
| Build status | Is it still writing | Primary while building | One line + bar + count | Status row | Live (aria-live); per-unit list behind "Progress by unit" |
| Per-unit build list | Which unit is where | Secondary | Collapsed | Inline expansion | Unit cards and sidebar already show it |
| Unit cards | Open a unit | Primary content | Compact, 2-line summary, equal height | Card grid | Main launch point |
| Goal cards | Track goals | Secondary | Compact | Card grid | Summary line: done count, next due |
| Units-to-goals matrix | Planning reference | Contextual | Collapsed | Inline expansion | Rarely needed; table preserved with row headers |
| How to use / How it adapts | Help | Secondary | Collapsed rows | Grouped disclosure list | Read once, kept reachable |
| Improve in the background | Configure the improver | Advanced | Collapsed, mounted only when opened | Disclosure (lazy) | Stops a 4 s poll on every dashboard visit |
| Sources | Trust | Secondary | Shown when there are sources | List | Unchanged |
| Share, Listen | Tools | Secondary | Small neutral pill buttons, top right | Toolbar | Not competing with the next step |
| Assistant badge | Which tutor profile | Secondary | Small line under the head | Inline | Unchanged behaviour |
| Delete module | Destructive | Advanced | Own row at the bottom, explained | Row + confirm dialog | Separated from reading; still confirmed |

## Patterns used

- Native `<details>/<summary>` for every disclosure: keyboard and screen-reader support for free; height animates via
  `::details-content` where supported, instant elsewhere and under `prefers-reduced-motion`.
- No new modals. The existing confirm stays for delete; Share keeps its dialog.
- Layout adapts: the Today card is two columns above 860 px and stacks below; the head tools move under the title
  below 600 px; disclosure hints hide on phones; no horizontal overflow at 320, 400, 768, 1024, 1280 in the
  default, dark, hc-dark, lowvis, compact and easy presets.
- Section ids for the sidebar and the "On this page" rail: overview, units, goals, manage (was overview, how).

## Verification (cloud copy, mock mode `?mock=1`)

tsc clean; vitest 358 of 359 (the one failure, kit export check, needs `backend/` which was not in the cloud copy;
untouched by this change); `vite build` OK; `npm run check:layout` 0 findings; Playwright: disclosures open by click and
keyboard, the improver mounts only when opened, no page errors.

## Left / ideas

- Shell top bar: Read aloud, Tutor, Display and Creator are four equal-weight buttons. After U1 lands, consider icon
  buttons with labels on wide screens and an overflow menu on phones.
- Home: the create form shows level, code language and deadline at once; "Next: how do you want to learn?" could own them.
- Remember which disclosures a learner opened (per module) once there is a preferences store for UI state.
