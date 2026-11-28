# Design system: Learn Anything (complete contents, 22 Nov 2026)

Published as a claude.ai Design System artifact (private to the owner); this file is the full local copy. Values come from web/src/styles/hub.css, module.css, app.css and module/dashboard.css.

## Colour tokens (light / dark, with usage)

| Token | Light | Dark | Usage |
|---|---|---|---|
| bg | #faf9f5 | #1f1e1d | Page background. |
| bg2 | #f5f3ee | #252422 | Alternate section band; build status surface. |
| panel | #efede5 | #2a2927 | Panels, sidebar, grouped settings. |
| panel2 | #e7e4da | #353330 | Selected sidebar item; neutral chips. |
| ink | #1f1e1d | #eceae3 | Body text and headings on bg, bg2, panel. |
| mute | #64635e | #adaaa1 | Secondary text, metadata, eyebrows. |
| edge | #8f8c82 | #7a776f | Unfilled status dots, chevrons. |
| line | #e5e4df | #3a3835 | Hairlines: card and section borders. |
| line2 | #d3d0c6 | #4a4743 | Control borders (buttons, inputs). |
| blue | #a3492a | #e39274 | Primary action fill and links (historic name: a deep terracotta). |
| accent | #c15f3c | #e08a66 | Live state: progress bars, pulses, focus ring. |
| onacc | #faf9f5 | #1f1e1d | Text on blue, accent, green, red fills. |
| cwbg | #f8ece5 | #2e2521 | Next-step and callout background. |
| green | #3d6e35 | #9cc98a | Studied / done status. |
| red | #a8323e | #f08c8f | Errors, failed status, destructive actions. |
| hl | #f6e8c8 | #3a3122 | Highlights; "writing" chips. |
| warnbg | #f6e3e2 | #3a2326 | Warning background. |
| nobg | #f3dcdc | #45262a | Wrong-answer background. |
| teal | #2c6b63 | #74bfb3 | Category colour 1 in figures. |
| acc | #3d6286 | #93b0d6 | Cool category colour in figures and code numbers. |
| neg | #9c2b36 | #f4a3a3 | Negative values in figures. |
| codebg | #f3f1ea | #262523 | Code block background. |
| lvl-s | #dce7d6 | #2d3b2b | Level tag "Simple" background. |
| lvl-s-ink | #2e4a2b | #d5e8cc | Text on lvl-s. |
| lvl-m | #f1e2bf | #463a1d | Level tag "Building up" background. |
| lvl-m-ink | #5a410c | #f2e2bd | Text on lvl-m. |
| lvl-h | #f1d7cb | #4a2b21 | Level tag "Harder" background. |
| lvl-h-ink | #7a3219 | #f5d3c5 | Text on lvl-h. |
| code-cm | #5d6b4c | #a9bb95 | Code comments. |
| code-kw | #8a3a62 | #e0a3c6 | Code keywords. |
| code-st | #8a5a10 | #dcb46a | Code strings. |
| code-nu | #3d6286 | #9cb7da | Code numbers. |
| c1 | #2c6b63 | #74bfb3 | Category colour 1 in figures, concept-map tags and unit accents. |
| c2 | #a3492a | #e39274 | Category colour 2 in figures, concept-map tags and unit accents. |
| c3 | #8a4374 | #d99cc4 | Category colour 3 in figures, concept-map tags and unit accents. |
| c4 | #5f568c | #b4a9e0 | Category colour 4 in figures, concept-map tags and unit accents. |
| c5 | #80600f | #d9b061 | Category colour 5 in figures, concept-map tags and unit accents. |

All text pairs used (ink, mute on bg, bg2, panel, cwbg; onacc on blue and green; blue and red on bg) pass WCAG AA (4.5:1+) in both themes.

## Type

Families: serif: "Newsreader", "STIX Two Text", Georgia, serif; sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace (Newsreader and Inter are hosted fonts, no font files).

| Group | Style | Size | Line height | Weight |
|---|---|---|---|---|
| Reading (Newsreader) | h1 | 54px | 1.06 | 560 |
| Reading (Newsreader) | h2 | 36px | 1.14 | 600 |
| Reading (Newsreader) | h3-card | 20px | 1.2 | 600 |
| Reading (Newsreader) | lead | 20px | 1.6 | 400 |
| Reading (Newsreader) | body | 18px | 1.65 | 400 |
| Interface (Inter) | stat | 30px | 1.2 | 650 |
| Interface (Inter) | control | 15px | 1.3 | 500 |
| Interface (Inter) | row-title | 15px | 1.3 | 600 |
| Interface (Inter) | meta | 13px | 1.45 | 500 |
| Interface (Inter) | eyebrow | 13px | 1.3 | 600 |
| Interface (Inter) | chip | 12px | 1.4 | 600 |
| Code | code | 15px | 1.55 | 400 |

## Spacing

| Token | Value | Usage |
|---|---|---|
| space-1 | 4px | Gap inside a chip or between dots. |
| space-2 | 8px | Gap between buttons in a row. |
| space-3 | 12px | Card grid gap; section-head bottom margin. |
| space-4 | 16px | Card and disclosure-row inline padding. |
| space-5 | 20px | Today card padding; head gap. |
| space-6 | 28px | Gap above a section heading. |
| tap | 44px | Minimum height of any control (52px in low vision). |
| dash-max | 76rem | Max width of dashboard content. |

## Radius

| Token | Value | Usage |
|---|---|---|
| radius-sm | 6px | Inputs, small controls. |
| radius-md | 8px | Buttons, callouts. |
| radius-lg | 10px | Panels and long-form cards. |
| radius-xl | 12px | Dashboard surfaces: today card, grouped lists, cards. |
| radius-pill | 999px | Status chips, toolbar pills (Listen, Share). |

## Shadow

| Token | Value | Usage |
|---|---|---|
| shadow-hover | 0 2px 10px rgba(60,48,36,.14) | Card hover only; surfaces are otherwise flat with hairlines. |

## Motion

180 ms, cubic-bezier(.2,.7,.2,1), only to explain a change (disclosure height, chevron, progress bar); status pulses 1.8 s; all motion off under prefers-reduced-motion. Feedback thumbs: wiggle and glow as they scroll into view, pop when pressed.

## Brand book (README of the artifact, verbatim)

# Learn Anything

The design system of Learn Anything, the local-first learning platform that turns any request or set of course materials into a Study Hub style module: a dashboard, units built from sections and steps, checks, a concept map, a tutor and read-aloud. Built from the app's real stylesheets (`web/src/styles/hub.css`, `module.css`, `module/dashboard.css`); every value here is the one the app ships.

## Content fundamentals

- **Plain, second person, calm.** "Open MDPs and Bellman", "Your first unit opens as soon as its first section is written." No exclamation marks, no hype, no emoji.
- **Say what happens, then stop.** One sentence of reason under the next step; help text lives behind a disclosure.
- **Name the action on the button.** Buttons start with a verb and the object: *Open Q-learning*, *Delete…*, *Share*. A trailing ellipsis means a confirmation follows.
- **Tell zero, none and unavailable apart.** "0 / 9" (zero), "None set" (no deadline), "Nothing due" (empty queue), "Assistant unavailable" (failed to load).
- **British spelling** (colour, practise as a verb), sentence case everywhere, dates as *11 Jan 2027*.
- **No model names on learner screens** (owner rule), except the tutor's model menu.

## Visual foundations

**Two families, two jobs.** Reading text (titles, leads, card titles, lessons) is Newsreader, a book serif. Everything you operate (buttons, stats, labels, chips, meta) is Inter. Code is the system mono. Never mix within one element.

**Warm paper, one accent.** Surfaces are warm neutrals: `bg` for the page, `bg2` for alternate bands and status rows, `panel` for side areas. Text is `ink`; secondary text is `mute` (5.1:1 or better on every surface in both themes). `blue` (a deep terracotta; the name is historical) is the single action colour: one filled button per screen, plus links. `accent` means *live*: progress bars, pulses, the focus ring. `cwbg` tints the next-step area. State colours are only for state: `green` studied/done, `red` failed/destructive, `hl` writing.

**Borders, not shadows.** Structure comes from `line` hairlines and `radius-xl` (12px) on dashboard surfaces, `radius-lg` (10px) on long-form panels. The only shadow is `shadow-hover` on a card under the pointer.

**Hierarchy by size and weight, not by boxes.** Section headings are Newsreader h2 with a one-line Inter summary on the right (`meta`, `mute`). Eyebrows (`eyebrow`, 13px/600) name a block before its content. Stats are Inter 30px/650 with the denominator at 60% in `mute`.

**Density.** Controls are at least `tap` (44px; 52px in the low-vision preset). Card grids use `space-3` gaps and `space-4` padding; summaries clamp to two lines, leads to three.

**Presets, not one-offs.** The app has Display presets (large, high contrast light/dark, sepia, easy-read, sans, compact, low vision). Components use tokens only, so every preset works without extra rules.

**Motion.** 180ms, ease-out (`cubic-bezier(.2,.7,.2,1)`), only to explain a change: disclosure height, a chevron turning, a progress bar. Status pulses are slow (1.8s). Everything stops under `prefers-reduced-motion`.

## Layout and disclosure rules (the dashboard pattern)

1. **Glance:** title, the next step with its one primary button, four numbers, build status as one line and a bar.
2. **Explore:** unit cards, goal cards. Reference tables (which unit feeds which goal) sit in an inline disclosure underneath.
3. **Manage:** help, the background improver and similar settings are rows in a grouped list (`panel`-free, `bg` with `line` dividers) that expand in place; a panel that polls mounts only when opened. Destructive actions get their own row at the very bottom with a plain explanation and a confirmation.

Use the lightest pattern that fits: inline disclosure, then a side drawer (tutor, creator), then a dialog (share, confirm delete), then a page.

## Iconography

There is no icon set. The interface uses text labels and a few drawn primitives: status dots (filled `green` done, spinning `accent` ring writing, filled `red` failed, `edge` ring planned), a chevron for disclosures, a play triangle on Listen. No logo: the wordmark is "Learn Anything" set in Newsreader.

## Accessibility

WCAG 2.2 AA in both themes. Focus is a 2.5px `accent` ring (4–5px in high-contrast and low-vision). Status never relies on colour alone: every dot has a label or title, progress bars have values. Disclosures are native `details`/`summary`.


## Cover

960 x 288: name "Learn Anything" in Newsreader 88px two lines bottom left, tagline "Calm, local-first study pages: read first, act on one thing." in Inter 14px mute; right of x=480 colour blocks with radius-xl corners: blue 216x200 (bleeds off top), accent 96x152, ink 140x116, green 120x64, cwbg tint 216x64, hl pill 120x28; four line2 hairlines across the blocks at y 76, 140, 228, 264.

## Components and patterns in the app (from the redesigns, docs/UI_REDESIGN.md and docs/DASHBOARD_UX.md)

- Top bar: borderless ghost buttons with 16px line icons, grouped (Page tools: Read aloud, Display | Panels: Tutor, Creator); pressed state fills panel2 with blue text; search is a pill on bg2.
- Sidebar groups: Learn, Units, Goals (collapsible, count chip), This module, Learn Anything (All modules, Other modules collapsible, Installs). Menu hides the sidebar on wide screens.
- One accent action per view (blue fill); Listen, Video, Share are neutral pills (radius-pill, line2 border).
- Disclosure rows (native details) inside a bg card with line dividers and a rotating chevron; inline variant in blue text.
- Today card: cwbg next-step half with the only primary button, 2x2 stats grid; build status as one line + bar.
- Module cards: 17.5rem min, 2-line summary, 4.5rem progress bar, Share and Delete 32px icon buttons.
- Segmented choices (learning style): panel2 track, selected option on bg with shadow, help line under.
- Question box: bg field with toolbar inside (Attach, Next: learning style, Create module).
- Tutor personas instead of model names: Fast, Balanced, Thoughtful, Deep-thinking, Coding, Quick-check, specialists; memory chip icon + GB + use line; model cards with teal score meter.
- Overlays and expanded tutor blur the page (5-6px). Read aloud: one floating mini player at bottom centre while reading.
- Steps: level tag left, Listen/Ask/Video ghost buttons right; non-current steps fade their tools to 30%.
- Display presets that every component must survive: default, large, hc-light, hc-dark, sepia, easy, sans, compact, lowvis.
