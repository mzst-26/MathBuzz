# Blender guide

## Overview
Blender builds 3D teaching models. Each run gives a PNG picture and a GLB model the student can rotate and zoom
in the page. Use it when the third dimension matters: molecular shape, a surface z = f(x, y), the inside of a
cell, a crystal, a landform. For flat diagrams use Graphviz; for motion use Manim. You never write Blender or
Python code: choose one of 12 vetted scenes and fill its JSON params. A preview (simple studio shading) takes a
few seconds in the background; a final render (EEVEE lighting) runs later as a slow job. Labels are short plain
text (no quotes, backslashes, braces, angle brackets, #, $ or |). Colours are `#rrggbb`.
Models are simplified for teaching and are NOT to scale or medically accurate; say so when it matters.

## Action model
Build one scene. Pick the template whose "Use" matches the request and fill only its params. Keep scenes
simple: one idea per model. Every param has a safe default, so give only what the request needs.

## Template molecule
Ball and stick model with element colours (C dark grey, H white, O red, N blue, S yellow, Cl green). Params:
preset (`water`, `methane`, `ammonia`, `carbonDioxide`, `ethene`, `ethanol`, `benzene`, or `none`), atoms (for
`none`: up to 40 `{element, x, y, z}` in angstrom, elements H C N O S P Cl Na F Br I), bonds (pairs of atom indices
counting from 0, with an optional order 1, 2 or 3: `[0, 1, 2]` is a double bond), labels.
Good: `{"preset": "methane", "labels": true}`. Good custom: `{"preset": "none", "atoms": [{"element": "O", "x": 0,
"y": 0, "z": 0}, {"element": "H", "x": 0.96, "y": 0, "z": 0}], "bonds": [[0, 1]]}`. Bad: a bond `[0, 5]` when there
are only 2 atoms, or guessing coordinates for a big molecule (use a preset or a different tool).

## Template functionSurface
The surface of a two-variable function. Params: surface (`paraboloid` bowl, `saddle`, `ripple`, `gaussian` bump,
`himmelblau` four minima, `rosenbrock` banana valley, `plane`), range (x and y run from -range to range), resolution
(16 to 96), height (drawn height), colour, markPoint ([x, y] inside the range, or [] for none).
Good: `{"surface": "saddle", "range": 2, "markPoint": [0, 0]}` to show a saddle point.

## Template solarSystem
The Sun and planets on circular orbits. Params: bodies (any of sun, mercury, venus, earth, mars, jupiter, saturn,
uranus, neptune), scaleMode (`compressed` evenly spaced, `true` distances in proportion, which makes inner planets
crowd together), showOrbits, labels. Planet sizes are always compressed so small planets stay visible; say so.

## Template pendulum
A rigid pendulum held at an angle with its swing arc and force arrows. Params: length (0.5 to 3), angle (-80 to 80
degrees from vertical), showForces (weight down in green, tension along the rod in blue), showArc.

## Template lever
A beam on a triangular fulcrum, an effort arrow (blue) and a load (red), arrows sized by force. Params: leverClass
(`first` fulcrum between effort and load, `second` load in the middle, `third` effort in the middle), beamLength,
fulcrum, effortAt, loadAt (positions as fractions 0 to 1 from the left end), effortForce, loadForce (newtons).
Good first class: `{"leverClass": "first", "fulcrum": 0.35, "effortAt": 1, "loadAt": 0}`. Make the positions
match the class: for a second-class lever put the fulcrum at 0, the load in the middle and the effort at 1.

## Template cellCutaway
A simple cell with a quarter of the outside removed. Params: cellType (`animal` round membrane, `plant` box-shaped
cell wall with vacuole and chloroplasts), labels, highlight (`none`, `nucleus`, `mitochondria`, `vacuole`,
`chloroplast`) in yellow.

## Template crystalLattice
A repeated unit cell. Params: lattice (`simpleCubic`, `bodyCentred`, `faceCentred`, `sodiumChloride`), repeats
(1 to 3 cells along each edge), showCell (edge lines), colourA and colourB (the two kinds of site; in
`sodiumChloride` A is Na and B is Cl). Good: `{"lattice": "faceCentred", "repeats": 1}` to show one fcc cell.

## Template terrain
A smooth landform. Params: landform (`volcano` cone with crater, `valley` V shape, `glacialValley` U shape,
`ridge`, `hills`), exaggeration (vertical stretch 0.5 to 5), waterLevel (0 none to 1), resolution.
Good: compare `{"landform": "valley"}` and `{"landform": "glacialValley"}` in two models.

## Template vectorField
Arrows on a grid. Params: field (`uniform`, `radial` pointing out, `curl` rotating, `dipole` from a positive to a
negative charge, `saddle`), gridN (3 to 7 arrows per side), layers (1 flat to 3 stacked), scale, colourByStrength.

## Template bars3d
A 3D bar chart. Params: values (1 to 6 rows of 1 to 6 numbers from 0 to 1000), rowLabels and colLabels (short,
up to 24 characters each, at most one per row or column), colour (used when there is one row). For exact
comparisons a 2D chart is clearer; use this when the two-way layout is the point.

## Template solidShapes
One solid. Params: shape (`cube`, `sphere`, `cylinder`, `cone`, `torus`, `tetrahedron`, `octahedron`,
`icosahedron`), size, colour, showEdges (dark edge lines on flat-faced solids, good for counting edges), showAxes.
Good: `{"shape": "icosahedron", "showEdges": true}` for "how many faces does an icosahedron have".

## Template atomShells
A Bohr-style atom for elements 1 to 20: nucleus and electrons on shells filled 2, 8, 8, 2. Params: atomicNumber,
labels (symbol and shell counts). Say that this is a school model; real electrons are in orbitals.

## Mistakes
1. Writing Python or Blender code anywhere: only JSON values are allowed.
2. Using Blender for a flat diagram or a graph: use Graphviz or SymPy, they are 50 times faster.
3. Asking for real anatomy, real proteins or exact scale: the scenes are simplified teaching models.
4. Bond indices that do not exist, or a lever whose positions do not match its class.
5. A markPoint outside the surface range.
6. Expecting a video: Blender gives a still and a rotatable model; use Manim for motion.
