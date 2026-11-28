#lever template, positions are fractions of the beam from its left end
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

length = p["beamLength"]
left = -length / 2


#the x position of a fraction along the beam
def along(fraction):
    return left + length * fraction


wood = lablender.material("beam", "#b45309", roughness=0.8)
lablender.box((0, 0, 1.0), (length, 0.4, 0.15), wood)
pivotX = along(p["fulcrum"])
bpy = lablender.bpy
bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.45, depth=0.6, location=(pivotX, 0, 0.62))
lablender.finishObject(lablender.material("fulcrum", "#475569"), smooth=False)
biggest = max(p["effortForce"], p["loadForce"])
effortX = along(p["effortAt"])
loadX = along(p["loadAt"])
effortLength = 0.5 + 2.0 * p["effortForce"] / biggest
loadLength = 0.5 + 2.0 * p["loadForce"] / biggest
effortMaterial = lablender.material("effort", "#2563eb")
loadMaterial = lablender.material("load", "#dc2626")
lablender.arrow((effortX, 0, 1.1 + effortLength), (effortX, 0, 1.12), 0.05, effortMaterial)
lablender.box((loadX, 0, 1.35), (0.5, 0.5, 0.5), loadMaterial)
lablender.arrow((loadX, 0, 1.0), (loadX, 0, 1.0 - loadLength), 0.05, loadMaterial)
facing = (math.radians(90), 0, 0)
lablender.text(f"effort {p['effortForce']:g} N", (effortX, -0.3, 1.4 + effortLength), 0.22, effortMaterial, facing)
lablender.text(f"load {p['loadForce']:g} N", (loadX, -0.3, 0.8 - loadLength), 0.22, loadMaterial, facing)
lablender.text(p["leverClass"] + " class lever", (0, -0.3, 4.2), 0.3, lablender.material("ink", "#0f172a"), facing)
lablender.camera((0, 0, 1.5), distance=length + 5, elevation=10, azimuth=0)
lablender.lights((0, 0, 1))
lablender.finish()
