#vector field template, arrows are scaled so the strongest one fits the grid spacing
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()



#the field vector at a point
def fieldAt(kind, x, y, z):
    if kind == "uniform":
        return (1.0, 0.0, 0.0)
    if kind == "radial":
        return (x, y, z)
    if kind == "curl":
        return (-y, x, 0.0)
    if kind == "saddle":
        return (x, -y, 0.0)
    ax = x - 1.0
    bx = x + 1.0
    ra = max(0.3, math.sqrt(ax * ax + y * y + z * z)) ** 3
    rb = max(0.3, math.sqrt(bx * bx + y * y + z * z)) ** 3
    return (ax / ra - bx / rb, y / ra - y / rb, z / ra - z / rb)


n = p["gridN"]
spacing = 1.2
points = []
for i in range(n):
    for j in range(n):
        for k in range(p["layers"]):
            x = (i - (n - 1) / 2.0) * spacing / 1.5
            y = (j - (n - 1) / 2.0) * spacing / 1.5
            z = (k - (p["layers"] - 1) / 2.0) * spacing / 1.5
            points.append((x, y, z))
vectors = []
strongest = 1e-9
for x, y, z in points:
    v = fieldAt(p["field"], x, y, z)
    strength = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    vectors.append((v, strength))
    strongest = max(strongest, strength)
palette = ["#60a5fa", "#3b82f6", "#2563eb", "#7c3aed", "#db2777"]
materials = []
for hexText in palette:
    materials.append(lablender.material(hexText, hexText))
for index in range(len(points)):
    x, y, z = points[index]
    v, strength = vectors[index]
    if strength < 1e-6:
        continue
    length = 0.7 * spacing * p["scale"] * strength / strongest
    end = (x + v[0] / strength * length, y + v[1] / strength * length, z + v[2] / strength * length)
    band = 2
    if p["colourByStrength"]:
        band = min(4, int(strength / strongest * 5))
    lablender.arrow((x, y, z), end, 0.025, materials[band])
lablender.camera((0, 0, 0), distance=4 + n * 1.6, elevation=50, azimuth=25)
lablender.lights()
lablender.finish()
