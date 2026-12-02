#atom shell template, shells fill 2 then 8 then 8 then 2 as in school chemistry
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

symbols = ["H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar",
           "K", "Ca"]
number = p["atomicNumber"]
capacity = [2, 8, 8, 2]
shells = []
left = number
for size in capacity:
    if left <= 0:
        break
    shells.append(min(size, left))
    left -= min(size, left)
lablender.sphere((0, 0, 0), 0.5, lablender.material("nucleus", "#dc2626", roughness=0.4))
ringMaterial = lablender.material("shell", "#94a3b8")
electron = lablender.material("electron", "#2563eb", roughness=0.3)
for s in range(len(shells)):
    radius = 1.2 + 0.9 * s
    segments = 72
    for k in range(segments):
        a = 2 * math.pi * k / segments
        b = 2 * math.pi * (k + 1) / segments
        lablender.rod((radius * math.cos(a), radius * math.sin(a), 0), (radius * math.cos(b), radius * math.sin(b), 0),
                      0.015, ringMaterial, vertices=6)
    for e in range(shells[s]):
        a = 2 * math.pi * e / shells[s] + s * 0.3
        lablender.sphere((radius * math.cos(a), radius * math.sin(a), 0), 0.14, electron, segments=12)
if p["labels"]:
    ink = lablender.material("ink", "#0f172a")
    counts = []
    for count in shells:
        counts.append(str(count))
    title = symbols[number - 1] + "  " + ", ".join(counts)
    lablender.text(title, (0, -1.0 - 0.9 * len(shells), 0.05), 0.45, ink, (0, 0, 0))
lablender.camera((0, 0, 0), distance=6 + 2.2 * len(shells), elevation=60, azimuth=0)
lablender.lights()
lablender.finish()
