#cell cutaway template, a quarter of the outer shell is removed with a boolean cut
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

bpy = lablender.bpy
plant = p["cellType"] == "plant"


#the colour of a part, brighter when it is highlighted
def partColour(name, normal):
    if p["highlight"] == name:
        return "#facc15"
    return normal


if plant:
    bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 0, 0))
    shell = lablender.finishObject(lablender.material("wall", "#16a34a", roughness=0.8, alpha=0.9), smooth=False)
    bpy.ops.object.modifier_add(type="BEVEL")
    shell.modifiers[-1].width = 0.4
    shell.modifiers[-1].segments = 4
else:
    shell = lablender.sphere((0, 0, 0), 2.0, lablender.material("membrane", "#f9a8d4", roughness=0.6), segments=48)
bpy.ops.object.modifier_add(type="SOLIDIFY")
shell.modifiers[-1].thickness = 0.08
bpy.ops.mesh.primitive_cube_add(size=2.6, location=(1.3, -1.3, 1.3))
cutter = bpy.context.active_object
cut = shell.modifiers.new("cut", "BOOLEAN")
cut.operation = "DIFFERENCE"
cut.object = cutter
bpy.context.view_layer.objects.active = shell
for modifier in list(shell.modifiers):
    bpy.ops.object.modifier_apply(modifier=modifier.name)
bpy.data.objects.remove(cutter, do_unlink=True)
parts = [("nucleus", (0.1, 0.2, 0.0), 0.65, partColour("nucleus", "#7c3aed"))]
parts.append(("mitochondria", (0.9, -0.6, -0.5), 0.25, partColour("mitochondria", "#f97316")))
parts.append(("mitochondria", (-0.9, 0.6, 0.7), 0.25, partColour("mitochondria", "#f97316")))
if plant:
    parts.append(("vacuole", (-0.5, -0.4, -0.6), 0.75, partColour("vacuole", "#93c5fd")))
    parts.append(("chloroplast", (1.0, 0.8, 0.6), 0.25, partColour("chloroplast", "#22c55e")))
    parts.append(("chloroplast", (-1.1, -1.0, 0.8), 0.25, partColour("chloroplast", "#22c55e")))
ink = lablender.material("ink", "#0f172a")
labelled = []
for name, location, size, colour in parts:
    obj = lablender.sphere(location, size, lablender.material(name, colour, roughness=0.5))
    if name == "mitochondria" or name == "chloroplast":
        obj.scale = (1.8, 1.0, 1.0)
    if p["labels"] and name not in labelled:
        labelled.append(name)
        lablender.text(name, (location[0], location[1] - 0.2, location[2] + size + 0.35), 0.22, ink)
lablender.camera((0, 0, 0), distance=10, elevation=30, azimuth=45)
lablender.lights()
lablender.finish()
