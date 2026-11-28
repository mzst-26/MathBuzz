#crystal lattice template, kind 0 and kind 1 atoms use colour a and colour b
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

basis = {
    "simpleCubic": [(0, 0, 0, 0)],
    "bodyCentred": [(0, 0, 0, 0), (0.5, 0.5, 0.5, 1)],
    "faceCentred": [(0, 0, 0, 0), (0.5, 0.5, 0, 1), (0.5, 0, 0.5, 1), (0, 0.5, 0.5, 1)],
    "sodiumChloride": [(0, 0, 0, 0), (0.5, 0.5, 0, 0), (0.5, 0, 0.5, 0), (0, 0.5, 0.5, 0), (0.5, 0, 0, 1),
                       (0, 0.5, 0, 1), (0, 0, 0.5, 1), (0.5, 0.5, 0.5, 1)],
}
n = p["repeats"]
step = 2.0
kinds = [lablender.material("a", p["colourA"], roughness=0.3), lablender.material("b", p["colourB"], roughness=0.3)]
sizes = [0.35, 0.25]
placed = []
for i in range(n + 1):
    for j in range(n + 1):
        for k in range(n + 1):
            for bx, by, bz, kind in basis[p["lattice"]]:
                x = i + bx
                y = j + by
                z = k + bz
                if x > n or y > n or z > n:
                    continue
                key = (round(x, 3), round(y, 3), round(z, 3))
                if key in placed:
                    continue
                placed.append(key)
                centre = n / 2.0
                location = ((x - centre) * step, (y - centre) * step, (z - centre) * step)
                lablender.sphere(location, sizes[kind], kinds[kind], segments=16)
if p["showCell"]:
    edge = lablender.material("cell", "#334155")
    h = n * step / 2.0
    corners = []
    for cx in (-h, h):
        for cy in (-h, h):
            for cz in (-h, h):
                corners.append((cx, cy, cz))
    for a in range(len(corners)):
        for b in range(a + 1, len(corners)):
            same = 0
            for axis in range(3):
                if corners[a][axis] == corners[b][axis]:
                    same += 1
            if same == 2:
                lablender.rod(corners[a], corners[b], 0.03, edge, vertices=8)
lablender.camera((0, 0, 0), distance=6 + n * 5, elevation=25, azimuth=35)
lablender.lights()
lablender.finish()
