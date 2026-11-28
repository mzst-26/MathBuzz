#function surface template, the surface is scaled so its height fits the chosen height
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()



#the surfaces by name
def surfaceValue(name, x, y):
    if name == "paraboloid":
        return x * x + y * y
    if name == "saddle":
        return x * x - y * y
    if name == "ripple":
        return math.sin(math.sqrt(x * x + y * y) * 2.0)
    if name == "gaussian":
        return math.exp(-(x * x + y * y))
    if name == "himmelblau":
        return (x * x + y - 11) ** 2 + (x + y * y - 7) ** 2
    if name == "rosenbrock":
        return (1 - x) ** 2 + 100 * (y - x * x) ** 2
    return 0.5 * x + 0.3 * y


n = p["resolution"]
span = p["range"]
heights = []
for i in range(n + 1):
    row = []
    for j in range(n + 1):
        x = -span + 2 * span * i / n
        y = -span + 2 * span * j / n
        row.append(surfaceValue(p["surface"], x, y))
    heights.append(row)
low = heights[0][0]
high = heights[0][0]
for row in heights:
    for value in row:
        low = min(low, value)
        high = max(high, value)
scale = p["height"] / max(high - low, 1e-9)
size = 4.0
vertices = []
for i in range(n + 1):
    for j in range(n + 1):
        vertices.append((-size + 2 * size * i / n, -size + 2 * size * j / n, (heights[i][j] - low) * scale))
faces = []
for i in range(n):
    for j in range(n):
        a = i * (n + 1) + j
        faces.append((a, a + n + 1, a + n + 2, a + 1))
surfaceMaterial = lablender.material("surface", p["colour"], roughness=0.45)
lablender.meshObject("surface", vertices, faces, surfaceMaterial)
axisMaterial = lablender.material("axes", "#334155")
lablender.arrow((-size - 0.5, -size - 0.5, 0), (size + 1, -size - 0.5, 0), 0.03, axisMaterial)
lablender.arrow((-size - 0.5, -size - 0.5, 0), (-size - 0.5, size + 1, 0), 0.03, axisMaterial)
lablender.arrow((-size - 0.5, -size - 0.5, 0), (-size - 0.5, -size - 0.5, p["height"] + 1), 0.03, axisMaterial)
lablender.text("x", (size + 1.3, -size - 0.5, 0.2), 0.4, axisMaterial)
lablender.text("y", (-size - 0.5, size + 1.3, 0.2), 0.4, axisMaterial)
if len(p["markPoint"]) == 2:
    mx = p["markPoint"][0]
    my = p["markPoint"][1]
    mz = (surfaceValue(p["surface"], mx, my) - low) * scale
    point = (mx / span * size, my / span * size, mz + 0.12)
    lablender.sphere(point, 0.15, lablender.material("mark", "#dc2626"))
lablender.camera((0, 0, p["height"] / 3), distance=15, elevation=32, azimuth=35)
lablender.lights((0, 0, 0))
lablender.finish()
