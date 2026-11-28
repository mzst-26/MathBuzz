#terrain template, heights come from simple formulas so every landform is smooth and clear
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()



#the height of a landform at x and y between -1 and 1
def heightAt(form, x, y):
    r = math.sqrt(x * x + y * y)
    if form == "volcano":
        cone = max(0.0, 1.0 - r * 1.2)
        crater = 0.35 * math.exp(-(r * r) / 0.02)
        return cone - crater
    if form == "valley":
        return 0.8 * abs(x) ** 1.2 + 0.1 * y
    if form == "glacialValley":
        return 0.9 * min(1.0, (abs(x) / 0.6) ** 4) + 0.05 * y
    if form == "ridge":
        return math.exp(-(x * x) / 0.08) * (0.8 + 0.2 * math.cos(y * 3))
    return 0.25 * (math.sin(x * 4) * math.cos(y * 3) + 1) + 0.15 * math.sin(y * 7 + x)


n = p["resolution"]
size = 5.0
vertices = []
for i in range(n + 1):
    for j in range(n + 1):
        x = -1 + 2.0 * i / n
        y = -1 + 2.0 * j / n
        vertices.append((x * size, y * size, heightAt(p["landform"], x, y) * 2.0 * p["exaggeration"]))
faces = []
for i in range(n):
    for j in range(n):
        a = i * (n + 1) + j
        faces.append((a, a + n + 1, a + n + 2, a + 1))
lablender.meshObject("terrain", vertices, faces, lablender.material("ground", "#65a30d", roughness=0.9))
if p["waterLevel"] > 0:
    level = p["waterLevel"] * 2.0 * p["exaggeration"]
    lablender.box((0, 0, level / 2), (size * 2, size * 2, level), lablender.material("water", "#38bdf8", alpha=0.7))
lablender.camera((0, 0, 0), distance=16, elevation=35, azimuth=30)
lablender.lights()
lablender.finish()
