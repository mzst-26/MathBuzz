# Assistants and visual-first toolkits

## 45 assistants
The 14 originals plus 31 specialists. Profiles live in `backend/learnanything/assistants/profiles/*.json` and follow `assistants/spec.py`.

New: guitar, piano, sound-design, anatomy, health, astronomy, geography, earth-science, drawing, painting, geometry, statistics, data-ai, web-dev, algorithms, cyber, databases, electronics, game-dev, economics, finance, law, philosophy, psychology, history, literature, photo-film, cooking, fitness, chess, ux-design.

A specialist wins over its broad parent when the request names it (piano over music, databases over programming). Broad ones still win for general requests.

## Visual and sound first
- `orchestration/priority.py` holds a "first" list per domain. These interactive items get +4, plain ones (table, cards, text-diagram, list, timeline) get -2 in those domains.
- Visual domains (music, biology, health, maths, coding, art, science, engineering, geography) always get an interactive pick, even with no cue word.
- Each profile has `toolkit: {first: [...], avoid: [...]}` (schema `toolkitSchema`, merged in `load.py`). `scouts.moduleToolkit` reads it, so a guitar module puts the fretboard first.
- `briefText` tells the writing model: show it, play it or move it before tabulating it.

## Widgets (25 interactive kinds)
Original 11 plus fretboard, note-map, rhythm-grid, sound-lab, anatomy (10 drawings), shape-lab, projectile, dice-lab, bit-flipper, sort-visualiser, pathfinder, colour-lab, paint-canvas, sketch-scene.
- Web: `web/src/experiences/*`, registered in `Experience.tsx`, gallery at `experiences-gallery.html`.
- Backend validators: `experiences/more.py` (cleaners and settings shapes), merged in `registry.py`.
- sketch-scene items: x,y are the centre of a shape, in percent.

## How to add an assistant
Add a JSON profile, run `python3 -m unittest test_assistants_profiles test_assistants_select test_assistants_api` from `backend/tests` with `PYTHONPATH=..`, and update the count in `test_assistants_api.py`.
Limits: 6 rules per role and section kind, 25 words per rule, tool ids and templates must exist in `tools/`.
