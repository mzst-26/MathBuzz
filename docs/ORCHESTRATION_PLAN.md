# ORCHESTRATION_PLAN.md: how a course is designed and built (22 Nov 2026)

Problem: one big model call per section guessed the design alone, with small models picking tables. Nothing planned the experience across the course, tools were picked at the last second, and no agent knew what was done or left.

## 1. Idea
Small scout agents each read ONE short shelf of the toolkit and pick only what one section needs. The big model then writes the section from that brief. A course graph tells every agent what is done, what is left and what connects. A needs scout lists what to install, with one button.

## 2. Pipeline
1. Create form: while the learner types, the **needs scout** (`GET /api/orchestration/needs?q=`) lists missing tools, a vision model, voices, the runtime. One card, one "Install all" button (posts the ids to `/api/install/start`).
2. Planner (rules): course size, models, time (unchanged, ai/planner.py).
3. Blueprint, then outline per unit (unchanged). After the outline is stored the **course graph** gets the planned sections and their concepts.
4. Section queue. For each teaching section:
   - `Orchestra.brief()` runs 2 to 5 **scouts together** (asyncio.gather): teach = interactive, diagram, practice, media, tool; toolkit = diagram, practice, interactive; code = diagram, practice, tool; connections = practice.
   - The brief (picks, why, widget spec shape, graph digest) is added to the section prompt in place of the old keyword rule.
   - While the big model writes this section, the scouts of the **next** section already run (`prefetch`), so scouting costs no waiting.
5. After the section is checked, the assets it really used are written to the graph (`usedAssets`), so the next scouts avoid repeats and see what is done.

## 3. The toolkit (shelves)
`backend/learnanything/orchestration/shelves.json` (fixed) plus the tool shelf built from the installed tool manifests (`subjects`, `keywords`), nothing written twice.
- interactive: 11 widgets (music, maths, any subject), diagram: 10 templates, practice: 6, media: 4 (picture, scene, audio, video), tool: every installed tool.
- Each item: id, name, domains (several allowed: maths, coding, music, art, science, health, language, humanities, business, general), cues (words that point at it), use, needs (media).
- `domains.py` finds the domains of a subject (several at once, strongest first).

## 4. A scout (scouts.py)
1. Prefilter by domain and media availability, score by domain match and cue words in the section text, push down what was used in the last 3 sections (-4 each).
2. If one item clearly wins (score at least 3 and lead at least 1.5) take it, no model call.
3. Otherwise a tiny model gets at most 7 candidates (id, name, use), the section text fenced as data, and returns at most 1 to 2 ids (8 s limit). On any failure the best by rules is used.
4. A shelf with no cue hit offers nothing (practice is always offered).
So each model call is tiny (under about 600 tokens) and the models never see the whole toolkit.

## 5. Course graph (graph.py)
Stored per module in db meta (`orch.graph.<spaceId>`), at most 500 nodes. Nodes: section, concept. Edges: in, follows, teaches. It gives each scout a 600 character digest: done in this unit with the assets used, still to come, other sections teaching the same concepts. This is the small-context memory. Later: prerequisite edges from the blueprint, cross-unit links, asset-use edges for the Engagement Centre.

## 6. Speed
Scouts of a section run concurrently; the next section is scouted during the current write; rules decide most picks with no model; one fixed tiny model role (`intake`). Later: also fetch pictures and tool pictures for the next section while this one writes, and write two small sections at once when RAM allows.

## 7. Needs scout (needs.py)
Scores tool components by manifest keywords and subjects against the request, adds a vision model (`model:moondream`, 1.7 GB, tier `vision` in ai/tiers.json, second choice `qwen2.5vl:3b`) when the subject is seen (art, science, health, pictures), a voice if none is installed (phonon, 70 MB; kokoro for languages and music), the runtime if missing. Returns only what is NOT installed, with a reason and the total size.

## 8. Status
Built and tested: shelves, domains, scouts, graph, orchestra with prefetch, prompt brief, graph recording, needs scout and API, vision tier, web `install/InstallSuggest.tsx` in the Create form. Tests: backend/tests/test_orchestration.py.
Next: (a) unit-level design pass (one scout run per unit before outlines so the unit has a planned mix of assets); (b) use the vision model to check found pictures against their label text; (c) media/tool prefetch for the next section; (d) show "what was chosen and why" in the dashboard (Disclosure); (e) refine uses scouts too; (f) run with a real model on a music, a biology and a maths course and compare with the old output; (g) mock endpoint so the Install card shows in ?mock=1.
