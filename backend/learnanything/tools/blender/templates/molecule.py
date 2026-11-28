#molecule template, presets have known coordinates in angstrom, bonds are index pairs with an optional order
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

presets = {
    "water": ([("O", 0, 0, 0), ("H", 0.76, 0.59, 0), ("H", -0.76, 0.59, 0)], [(0, 1, 1), (0, 2, 1)]),
    "methane": ([("C", 0, 0, 0), ("H", 0.63, 0.63, 0.63), ("H", -0.63, -0.63, 0.63), ("H", -0.63, 0.63, -0.63),
                 ("H", 0.63, -0.63, -0.63)], [(0, 1, 1), (0, 2, 1), (0, 3, 1), (0, 4, 1)]),
    "ammonia": ([("N", 0, 0, 0.12), ("H", 0.94, 0, -0.27), ("H", -0.47, 0.81, -0.27), ("H", -0.47, -0.81, -0.27)],
                [(0, 1, 1), (0, 2, 1), (0, 3, 1)]),
    "carbonDioxide": ([("C", 0, 0, 0), ("O", 1.16, 0, 0), ("O", -1.16, 0, 0)], [(0, 1, 2), (0, 2, 2)]),
    "ethene": ([("C", 0.67, 0, 0), ("C", -0.67, 0, 0), ("H", 1.23, 0.92, 0), ("H", 1.23, -0.92, 0),
                ("H", -1.23, 0.92, 0), ("H", -1.23, -0.92, 0)],
               [(0, 1, 2), (0, 2, 1), (0, 3, 1), (1, 4, 1), (1, 5, 1)]),
    "ethanol": ([("C", -1.17, -0.4, 0), ("C", 0.17, 0.32, 0), ("O", 1.21, -0.63, 0), ("H", -1.99, 0.32, 0),
                 ("H", -1.26, -1.03, 0.89), ("H", -1.26, -1.03, -0.89), ("H", 0.26, 0.96, 0.89),
                 ("H", 0.26, 0.96, -0.89), ("H", 2.05, -0.15, 0)],
                [(0, 1, 1), (1, 2, 1), (0, 3, 1), (0, 4, 1), (0, 5, 1), (1, 6, 1), (1, 7, 1), (2, 8, 1)]),
}


#benzene as a ring of six carbons and six hydrogens
def benzene():
    atoms = []
    bonds = []
    for i in range(6):
        a = math.radians(60 * i)
        atoms.append(("C", 1.39 * math.cos(a), 1.39 * math.sin(a), 0))
    for i in range(6):
        a = math.radians(60 * i)
        atoms.append(("H", 2.48 * math.cos(a), 2.48 * math.sin(a), 0))
        bonds.append((i, (i + 1) % 6, 1 + i % 2))
        bonds.append((i, i + 6, 1))
    return atoms, bonds


if p["preset"] == "benzene":
    atoms, bonds = benzene()
elif p["preset"] in presets:
    atoms, bonds = presets[p["preset"]]
else:
    atoms = []
    for atom in p["atoms"]:
        atoms.append((atom["element"], atom["x"], atom["y"], atom["z"]))
    bonds = []
    for bond in p["bonds"]:
        order = 1
        if len(bond) == 3:
            order = bond[2]
        bonds.append((bond[0], bond[1], order))
materials = {}
for element, x, y, z in atoms:
    if element not in materials:
        materials[element] = lablender.material(element, lablender.elementColours[element], roughness=0.35)
    lablender.sphere((x, y, z), lablender.elementSizes[element], materials[element])
bondMaterial = lablender.material("bond", "#94a3b8", roughness=0.6)
for a, b, order in bonds:
    start = atoms[a][1:]
    end = atoms[b][1:]
    offsets = [0.0]
    if order == 2:
        offsets = [-0.07, 0.07]
    if order == 3:
        offsets = [-0.1, 0.0, 0.1]
    for shift in offsets:
        lablender.rod((start[0], start[1], start[2] + shift), (end[0], end[1], end[2] + shift), 0.06, bondMaterial)
if p["labels"]:
    ink = lablender.material("ink", "#0f172a")
    for element, x, y, z in atoms:
        lablender.text(element, (x, y - 0.1, z + 0.55), 0.3, ink)
size = 1.0
for element, x, y, z in atoms:
    size = max(size, abs(x), abs(y), abs(z))
lablender.camera((0, 0, 0), distance=4.5 * size + 3, elevation=25, azimuth=30)
lablender.lights()
lablender.finish()
