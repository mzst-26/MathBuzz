# Defect sweep: Learn Anything demo app (21 Nov 2026)

Scope: the demo app run from a copy (`/tmp/sweep/learn-anything`, port 8789, `./start --demo`), the Vite preview pages and mock routes (port 5179), and a repro page in the copy. Screenshots are in `docs/research/shots/`. Nothing in the repo was edited; the only additions are this file, `STYLE_BASELINE.md`, `tools/stylecheck.py`, `tools/test_stylecheck.py` and the shots folder.

Method: each page at 1280 and 400 px. A DOM pass measured every SVG `text`, every absolutely placed `.vlab` label, and every SVG node shape (`rect`, `circle`, `ellipse`, `polygon`) inside `.vis`, `.vfig`, `.vscene`, `.kmap` and bare SVGs. It reported text-text overlap, labels touching (gap under 4 px), labels crossing node shapes, labels sitting on connector lines (sampled path points), text outside its figure, overflowing and clipped elements, code line widths measured with a Range, broken images, page overflow and console errors. Scenes were stepped frame by frame with their Next button. Visual checks were done on the screenshots.

## Summary

| ID | Severity | Where | What |
|---|---|---|---|
| DEF-01 | high | Flow visual, edge labels | Edge labels touch each other and sit on connector lines (user-reported "flow" case) |
| DEF-02 | not reproduced | Cycle visual, 5 nodes | User-reported 5-node cycle did not reproduce at 1280 or 400 px |
| DEF-03 | high | Code panels | Escaped newlines make code one long line (user-reported MATLAB case) |
| DEF-04 | high | Exercise editor | Highlight layer clips long code lines with no scroll |
| DEF-05 | medium | Code panels at 400 px | Code wider than the panel scrolls sideways with no visible cue |
| DEF-06 | low | Code panels at 1280 px | Code element overflows its panel by 8 to 12 px |
| DEF-07 | high | Scene frame 6/6 | Badge text is taller than its box and spills out |
| DEF-08 | high | Kit "check yourself" card | Question text runs past its card and under an icon |
| DEF-09 | medium | Kit "problem hook" card | Text runs past the card edge and under an icon |
| DEF-10 | medium | Kit "analogy" card | Label crosses the edge of a circle |
| DEF-11 | medium | Kit "grid maze" card | "+10" label straddles a circle edge |
| DEF-12 | low | Kit heatmap at 400 px | Column headers 3 px apart and crowded |
| DEF-13 | low | Kit k-means cycle | Badge text runs to its border; not flagged by the DOM pass |
| DEF-14 | feature gap | Voices | Browser speech fallback still in the code (conflicts with PLAN_V3 D8) |
| DEF-15 | feature gap | Figures | Unknown figure kinds show a plain text message |
| DEF-16 | demo only | Demo content | Same figures in all five demo units; one figure repeated in a unit |
| DEF-17 | dev only | Mock UI | `/api/units/{id}/videos` not mocked, so 502 in `?mock=1` |

Pages with no defect measured: home, dashboard, concept map, learning and materials pages in the demo (no overlap, no overflow, no console errors). Page-level horizontal overflow was 0 px on every page at both widths. No broken images were found on the pages checked.

## Defects

### DEF-01 Flow visual: edge labels collide with each other and with connectors (high)
- Page: repro flow ("Edge labels on a flow", `web/src/unit/repro-main.tsx` in the copy, same component as the app); demo unit "The whole mechanism in one picture" (2 identical copies in the same unit).
- Component: `web/src/unit/visuals.tsx` `Flow` (line 259). Edge labels are rendered at line 322 with `Lab` (line 41), whose class `.vlab` is in `web/src/unit/unit.css:70`. Labels sit at the connector midpoint with no background.
- Measured, repro at 400 px: "done" box 230-261 x 598-614 and "repeat" box 262-302 x 599-615, gap 0 px, so they read as "donerepeat". "not yet, keep going" (95-214 x 598-614) has a connector line through its text. The "Stop when small enough" node starts at y 630, 16 px below the labels.
- Measured, repro at 1280 px: "first time round", "repeat" and "done" each sit on a connector line.
- Measured, demo unit at 1280 px: "input" (31x16), "compute" (55x16) and "use it" (34x16) sit on the connector line in both copies of the figure.
- Note: no label box intersects a node box in the repro, so the overlap is label-to-label and label-to-line. The user described label-to-box overlap; that exact case was not measured.
- Screenshots: `docs/research/shots/repro-flow-edge-labels-400.png`, `repro-flow-edge-labels-1280.png`, `demo-unit-basics-reinforcement-the-big-picture-1280-vis-02.png`.

### DEF-02 Cycle visual with five nodes: not reproduced (user report)
- Repro: five-node cycle (Collect data, Clean and split, Train the model, Evaluate on test set, Deploy and monitor) rendered through `Cycle` (`web/src/unit/visuals.tsx` line 128).
- Measured: 0 px text-text overlap and 0 px text-shape overlap at 1280 and 400 px. At 400 px "Deploy and monitor" wraps to three lines in a 54 px tall box, and the bottom-left arrow runs close to the box edge.
- The fixtures (`web/src/fixtures/unit-rl.json`) contain only a two-node cycle, so the reported case probably needs the exact content. Ask for it.
- Screenshots: `docs/research/shots/repro-cycle5-1280.png`, `repro-cycle5-400.png`.

### DEF-03 Code shown as one long line when newlines are escaped (high, user report)
- Repro: MATLAB snippet whose newlines are the two characters backslash and n (not line breaks). Rendered by `CodeLines` (`web/src/unit/code.tsx`), which splits on real line breaks through `web/src/lib/highlight.ts:63`.
- Measured at 400 px: one `.cl` line of 89 characters, 819 px wide in a 382 px panel, cut at the panel edge. At 1280 px the scroll width equals the panel width (1262 px), so no overflow. The same snippet with real newlines renders as six lines and does not overflow.
- Root cause (backend): `backend/learnanything/orchestrator/module_verify.py` lines 465-477 count lines with `len(code.splitlines())` and store `code[:6000]` as given. Escaped newlines therefore stay on one line, and the stage line mapping sees one line.
- Screenshots: `docs/research/shots/repro-matlab-escaped-newlines-400.png`, `repro-matlab-escaped-newlines-1280.png`; comparison `repro-matlab-real-newlines-400.png`.

### DEF-04 Exercise editor clips long code lines (high)
- Page: demo unit, the starter exercise `def discounted_sum(...)` (4th code block, `pre.ed-hl`); preview unit `def choose_action(...)` at 400 px.
- Component: `web/src/unit/blocks.tsx:239` (`pre.ed-hl` inside `.ed-area`), styles `web/src/unit/unit.css:151-153` (`.ed-area` and `.ed-hl` use `overflow:hidden`) and `unit.css:48` (`.ed-hl code` uses `width:max-content`).
- Measured, demo at 1280 px: content width 296 px, widest line 573 px, overflow hidden, so 277 px is cut off with no scroll. At 400 px: 267 px content, 573 px widest, 306 px cut off.
- Measured, preview at 400 px: 267 px content, 497 px widest, 230 px cut off.
- The textarea underneath scrolls, but the clipped highlight layer covers it, so the visible code does not match the editable text.
- Screenshots: `docs/research/shots/demo-unit-basics-reinforcement-the-big-picture-1280-code-03.png`, `demo-unit-basics-reinforcement-the-big-picture-400-code-03.png`, `preview-preview-unit-dark-400-code-02.png`.

### DEF-05 Code panels at 400 px: lines cut at the edge with no scroll cue (medium)
- Page: demo unit and preview unit at 400 px (`numbered` code panels, `.code pre`).
- Component: `web/src/unit/unit.css:48-54` (`.code pre`, overflow auto, `.cl` display block).
- Measured, preview at 400 px: first code panel (12 lines) widest line 472 px vs 338 px content, so 134 px is beyond the edge. Mock unit at 400 px: "target = r + (0 if done else gamma" is cut at the panel edge.
- No scrollbar is visible in the screenshot, so the cut line gives no clear hint that the code scrolls.
- Screenshot: `docs/research/shots/mock-mock-unit-m-m-rl-u-u-rl-400-code-01.png`, `preview-preview-unit-400-code-00.png`.

### DEF-06 Code element overflows its panel by 8 to 12 px at 1280 px (low)
- Page: demo unit and preview unit at 1280 px.
- Component: `web/src/unit/unit.css:48` (`.code pre code` with `width:max-content;min-width:100%`) together with the `-8px` margins on `.cl` (line 49).
- Measured: demo 376 px scroll width vs 368 px client width; preview 1171 vs 1163.
- Screenshot: `docs/research/shots/demo-unit-basics-reinforcement-the-big-picture-1280-code-00.png`.

### DEF-07 Scene badge text spills out of its box (high)
- Page: demo unit, third scene ("A loop that adds each term and then shrinks the weight"), frame 6 of 6.
- Component: scene renderer `web/src/kit/SceneView.tsx`, label fitting in `web/src/kit/diagram.js` (`wrap`, line 60; `fit`, line 72). `fit` returns a cut result when even the minimum size does not fit, and the text is then drawn anyway. This is a likely cause, not verified.
- Measured at 1280 px: text box 45x29 px inside a badge of 80x25 px. At 400 px: text 72x45 px inside a badge of 127x39 px. The text is taller than the badge.
- Screenshots: `docs/research/shots/demo-unit-basics-reinforcement-the-big-picture-1280-sceneframe-3-6.png`, `demo-unit-basics-reinforcement-the-big-picture-400-sceneframe-3-6.png`.
- The sweep caught this only after stepping the scene. Frame 1 looks correct, so animated scenes need every frame checked.

### DEF-08 Kit "check yourself" card: question runs past its card (high)
- Page: kit gallery, card "Check yourself" (`check-question`), also in units built from it.
- Component: `web/src/kit/recipes.js:563` (`check-question`), label fitting in `web/src/kit/diagram.js`.
- Measured at 1280 px: question text box 281-1039 px (758 px wide) inside a card 260-1019 px (759 px wide), so about 20 px past the right edge. The "?" icon circle at 277-303 px overlaps the first letter (overlap 567 px squared).
- Screenshots: `docs/research/shots/kit-check-feedback-1280.png`, `kit-check-feedback-400.png`.

### DEF-09 Kit "problem hook" card: text under an icon and past the edge (medium)
- Page: kit gallery, card "Which machine pays most?" (`problem-hook`, `web/src/kit/recipes.js:84`).
- Measured at 1280 px: text box 424-1158 px inside a card 391-1150 px, so 8 px beyond the right edge. The icon circle at 407-433 px overlaps the text (253 px squared).
- Screenshot: `docs/research/shots/kit-hook-bandit-1280.png` (the image shows the text running into the right border).

### DEF-10 Kit "analogy" card: label crosses a circle edge (medium)
- Page: kit gallery, card "Training is like seasoning soup" (`analogy`, `web/src/kit/recipes.js:63`).
- Measured at 1280 px: "is like" box 611-669 x 975-1000 px; the circle's bottom edge is at 980 px, so the label crosses it (overlap 290 px squared).
- Screenshot: `docs/research/shots/kit-analogy-soup-1280.png`.

### DEF-11 Kit "grid maze" card: "+10" straddles a circle edge (medium)
- Page: kit gallery, card "A walk through a grid" (`grid-path`, `web/src/kit/recipes.js:526`).
- Measured at 1280 px: "+10" box 593-638 x 22148-22178 px; circle 595-635 x 22159-22199 px (overlap 766 px squared), so the label sits half on the circle's edge.
- Screenshot: `docs/research/shots/kit-grid-maze-1280.png`.

### DEF-12 Kit heatmap at 400 px: column headers crowded (low)
- Page: kit gallery, card "Counting right and wrong" (`confusion-matrix`, `web/src/kit/recipes.js:341`; the heatmap is built at line 347).
- Measured at 400 px: "predicted spam" box 178-223 x 5643-5651 px and "predicted not spam" box 226-265 x 5636-5651 px, 3 px apart. The second header wraps to two lines.
- Screenshot: `docs/research/shots/kit-heatmap-labels-400.png`.

### DEF-13 Kit k-means cycle: badge text runs to its border (low, visual only)
- Page: kit gallery, card "The k-means loop" (`cycle`, `web/src/kit/recipes.js:163`).
- Seen in the 1280 px screenshot: "repeat until nothing changes" touches the right border of its badge and the icon touches the text. The DOM pass did not flag it because the badge text is not measured by the checker. Treat as a finding from the screenshot only.
- Screenshot: `docs/research/shots/kit-cycle-kmeans-1280.png`.

### DEF-14 Browser speech fallback still present (feature gap, not visual)
- Conflicts with PLAN_V3 D8 ("no browser speech at all").
- `web/src/lib/voice.ts:11` (comment: browser's own voice), `web/src/lib/voice.ts:232` (returns "Using the browser voice for now."), `web/src/lib/voice.ts:688` (`speechSynthesis` access). `web/src/lib/speech.ts:2` and `:132` (`canSpeak` falls back to `speechSynthesis`).

### DEF-15 Unknown figure kinds show a plain message (feature gap)
- `web/src/unit/visuals.tsx:600` renders "This figure type is not supported yet." for any kind not in the switch.

### DEF-16 Demo content repeats (demo only)
- The five demo units share the same figures (identical figure titles, checked by hash). "The whole mechanism in one picture" appears twice in one unit.
- Source: `backend/learnanything/ai/fake_module.py` (demo generator). So per-unit coverage in the demo is one content set, not five.

### DEF-17 Mock UI: videos endpoint not mocked (dev only)
- `?mock=1` pages call `/api/units/{id}/videos`, which `web/src/module/mock.ts` does not cover, so the Vite proxy returns 502 (no backend on 8765).

## Environment notes (not app defects)
- The first Vite run gave 403 for fonts: the copy's `node_modules` is a symlink to the repo, outside the Vite root. Fixed in the copy only, with `web/vite.sweep.config.ts` (`server.fs.allow`). All preview numbers above are from after this fix.
- Python exercises show "review-only" in the demo because bubblewrap (`bwrap`) is not installed. Shown in the server log.

## TODO, FIXME and placeholder features

Frontend (`web/src`), searched for TODO, FIXME, XXX, "not implemented", "not supported yet", "for now", "stub", "placeholder":
- `web/src/lib/voice.ts:11, 232, 688` and `web/src/lib/speech.ts:2, 132`: browser speech fallback (DEF-14). Unfinished against PLAN_V3 D8.
- `web/src/unit/visuals.tsx:600`: "This figure type is not supported yet." (DEF-15).
- `web/src/module/mock.ts:166, 193, 373`: mock-mode placeholder text, and a mock exercise check that looks for TODO. Mock only.
- `web/src/module/UnitRoute.tsx:2, 13`: placeholder card until the outline exists. By design.
- `web/src/lib/module.ts:49`: starter code "with TODO markers". By design (exercises).
- `web/src/kit/SceneView.tsx:255`: placeholder while the picture library loads. By design.
- `web/src/kit/diagram.js` and `web/src/kit/art.js`: neutral placeholder for refused formulas and missing pictures. By design.

Backend (`backend/learnanything`):
- `backend/learnanything/voices/base.py:70-89`: six abstract methods that raise NotImplementedError. Base class, by design.
- `backend/learnanything/ai/fake_module.py:293, 310` and `backend/learnanything/ai/fake_refine.py:128`: TODO starters in the demo content. Demo only.
- `backend/learnanything/orchestrator/exercises.py:104`: "still the starter code" reply. By design.
- The word "stub" in `orchestrator/modules.py:615, 745` is a feature name (stub attempt rule), not unfinished work.

## Limits of this sweep
- Visuals are measured by SVG shape and `.vlab` label boxes. HTML node boxes that are not SVG shapes are not measured against their labels.
- Labels sitting on a line are detected by sampling path points every 3 px, so very short lines can be missed.
- Scene frames are stepped with the Next button. Autoplaying scenes may show other frames; the Play control was not used.
- The demo units all share one content set, so the demo results describe one set of figures.
- The repro page exists only in the sweep copy (`/tmp/sweep/learn-anything/web/src/unit/repro-main.tsx`). Its visuals are hand-written to match the reported cases.
- Kit gallery and mock results are for dev pages (`kit-gallery.html`, `?mock=1`), which are not the production UI. The gallery recipes are the same ones that scenes use.
- Measurements are from one headless Chromium run per page and width.
