#pendulum template, the pivot is at height 3 and the bob hangs at the given angle
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

pivot = (0.0, 0.0, 3.0)
angle = math.radians(p["angle"])
length = p["length"]
bob = (length * math.sin(angle), 0.0, pivot[2] - length * math.cos(angle))
steel = lablender.material("steel", "#64748b", metallic=0.6, roughness=0.3)
lablender.box((0, 0, pivot[2] + 0.1), (1.6, 0.4, 0.2), lablender.material("support", "#475569"))
lablender.rod(pivot, bob, 0.025, steel)
lablender.sphere(bob, 0.22, lablender.material("bob", "#dc2626", roughness=0.3))
lablender.rod(pivot, (0, 0, pivot[2] - length - 0.3), 0.008, lablender.material("rest", "#94a3b8"))
if p["showArc"]:
    arcMaterial = lablender.material("arc", "#f59e0b")
    steps = 40
    for s in range(steps):
        a = -angle + 2 * angle * s / steps
        b = -angle + 2 * angle * (s + 1) / steps
        lablender.rod((length * math.sin(a), 0, pivot[2] - length * math.cos(a)),
                      (length * math.sin(b), 0, pivot[2] - length * math.cos(b)), 0.012, arcMaterial, vertices=6)
if p["showForces"]:
    weight = lablender.material("weight", "#16a34a")
    tension = lablender.material("tension", "#2563eb")
    lablender.arrow(bob, (bob[0], 0, bob[2] - 1.0), 0.03, weight)
    back = (bob[0] + (pivot[0] - bob[0]) * 0.45, 0, bob[2] + (pivot[2] - bob[2]) * 0.45)
    lablender.arrow(bob, back, 0.03, tension)
    lablender.text("weight", (bob[0] + 0.45, 0, bob[2] - 0.8), 0.18, weight, (math.radians(90), 0, 0))
    lablender.text("tension", (back[0] + 0.5, 0, back[2]), 0.18, tension, (math.radians(90), 0, 0))
lablender.camera((0, 0, 2), distance=7, elevation=8, azimuth=0)
lablender.lights((0, 0, 2))
lablender.finish()
