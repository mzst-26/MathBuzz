#solar system template, sizes are compressed so small planets stay visible
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

#distance in astronomical units, radius in earth radii and colour of each body
facts = {
    "sun": (0.0, 109.0, "#fbbf24"), "mercury": (0.39, 0.38, "#a8a29e"), "venus": (0.72, 0.95, "#fcd34d"),
    "earth": (1.0, 1.0, "#3b82f6"), "mars": (1.52, 0.53, "#dc2626"), "jupiter": (5.2, 11.2, "#d97706"),
    "saturn": (9.58, 9.45, "#eab308"), "uranus": (19.2, 4.0, "#67e8f9"), "neptune": (30.1, 3.9, "#2563eb"),
}
order = ["sun", "mercury", "venus", "earth", "mars", "jupiter", "saturn", "uranus", "neptune"]
chosen = []
for name in order:
    if name in p["bodies"]:
        chosen.append(name)
ink = lablender.material("ink", "#0f172a")
orbitMaterial = lablender.material("orbit", "#94a3b8")
reach = 1.0
for k in range(len(chosen)):
    name = chosen[k]
    distance, radius, colour = facts[name]
    if p["scaleMode"] == "true":
        place = distance * 3.0
    else:
        place = 2.0 + 1.6 * order.index(name)
        if name == "sun":
            place = 0.0
    size = 0.25 + 0.35 * math.log10(1 + radius)
    if name == "sun":
        size = 1.4
    angle = math.radians(35 * order.index(name))
    location = (place * math.cos(angle), place * math.sin(angle), 0)
    reach = max(reach, place)
    lablender.sphere(location, size, lablender.material(name, colour, roughness=0.7), segments=32)
    if p["showOrbits"] and name != "sun":
        segments = 96
        for s in range(segments):
            a = 2 * math.pi * s / segments
            b = 2 * math.pi * (s + 1) / segments
            lablender.rod((place * math.cos(a), place * math.sin(a), 0), (place * math.cos(b), place * math.sin(b), 0),
                          0.02, orbitMaterial, vertices=6)
    if p["labels"]:
        lablender.text(name.capitalize(), (location[0], location[1], size + 0.5), 0.45, ink)
lablender.camera((0, 0, 0), distance=reach * 2.2 + 6, elevation=45, azimuth=20)
lablender.lights()
lablender.finish()
