#3d bar chart template, the tallest bar is 4 units high
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

values = p["values"]
rows = len(values)
cols = 0
biggest = 1e-9
for row in values:
    cols = max(cols, len(row))
    for value in row:
        biggest = max(biggest, value)
shades = ["#1d4ed8", "#0891b2", "#7c3aed", "#db2777", "#ea580c", "#16a34a"]
ink = lablender.material("ink", "#0f172a")
lablender.box((0, 0, -0.05), (cols * 1.4 + 1, rows * 1.4 + 1, 0.1), lablender.material("floor", "#e2e8f0"))
for r in range(rows):
    colour = p["colour"]
    if rows > 1:
        colour = shades[r % len(shades)]
    mat = lablender.material(f"row{r}", colour, roughness=0.4)
    for c in range(len(values[r])):
        height = max(0.02, 4.0 * values[r][c] / biggest)
        x = (c - (cols - 1) / 2.0) * 1.4
        y = (r - (rows - 1) / 2.0) * 1.4
        lablender.box((x, y, height / 2), (0.9, 0.9, height), mat)
        lablender.text(f"{values[r][c]:g}", (x, y - 0.6, height + 0.3), 0.25, ink)
for r in range(min(rows, len(p["rowLabels"]))):
    y = (r - (rows - 1) / 2.0) * 1.4
    lablender.text(p["rowLabels"][r], (-(cols * 1.4) / 2 - 1.0, y, 0.1), 0.3, ink, (0, 0, 0))
for c in range(min(cols, len(p["colLabels"]))):
    x = (c - (cols - 1) / 2.0) * 1.4
    lablender.text(p["colLabels"][c], (x, -(rows * 1.4) / 2 - 0.9, 0.1), 0.3, ink, (0, 0, 0))
lablender.camera((0, 0, 1.2), distance=8 + max(rows, cols) * 1.5, elevation=35, azimuth=30)
lablender.lights()
lablender.finish()
