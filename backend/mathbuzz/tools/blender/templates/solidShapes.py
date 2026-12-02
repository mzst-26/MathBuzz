#solid shapes template, edges are drawn as thin rods along every mesh edge
import math
import sys

sys.path.insert(0, sys.argv[sys.argv.index("--") + 3])

import lablender

p = lablender.loadParams()
lablender.resetScene()

bpy = lablender.bpy
size = p["size"]
shape = p["shape"]
mat = lablender.material("solid", p["colour"], roughness=0.4, alpha=0.85)
if shape == "cube":
    bpy.ops.mesh.primitive_cube_add(size=size)
elif shape == "sphere":
    bpy.ops.mesh.primitive_uv_sphere_add(radius=size / 2, segments=32, ring_count=16)
elif shape == "cylinder":
    bpy.ops.mesh.primitive_cylinder_add(radius=size / 2, depth=size, vertices=32)
elif shape == "cone":
    bpy.ops.mesh.primitive_cone_add(radius1=size / 2, depth=size, vertices=32)
elif shape == "torus":
    bpy.ops.mesh.primitive_torus_add(major_radius=size / 2, minor_radius=size / 6)
elif shape == "tetrahedron":
    bpy.ops.mesh.primitive_cone_add(radius1=size / 2, depth=size * 0.8, vertices=3)
elif shape == "octahedron":
    vertices = [(size / 2, 0, 0), (-size / 2, 0, 0), (0, size / 2, 0), (0, -size / 2, 0), (0, 0, size / 2),
                (0, 0, -size / 2)]
    faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    made = lablender.meshObject("octahedron", vertices, faces, None, smooth=False)
    bpy.context.view_layer.objects.active = made
else:
    bpy.ops.mesh.primitive_ico_sphere_add(radius=size / 2, subdivisions=1)
solid = bpy.context.view_layer.objects.active
solid.data.materials.append(mat)
smoothShapes = ("sphere", "cylinder", "cone", "torus")
if p["showEdges"] and shape not in smoothShapes:
    edgeMaterial = lablender.material("edges", "#0f172a")
    corners = []
    for vertex in solid.data.vertices:
        world = solid.matrix_world @ vertex.co
        corners.append((world[0], world[1], world[2]))
    for edge in solid.data.edges:
        a = corners[edge.vertices[0]]
        b = corners[edge.vertices[1]]
        lablender.rod(a, b, 0.02, edgeMaterial, vertices=8)
if p["showAxes"]:
    axisMaterial = lablender.material("axes", "#64748b")
    for end, name in (((size, 0, 0), "x"), ((0, size, 0), "y"), ((0, 0, size), "z")):
        lablender.arrow((0, 0, 0), end, 0.02, axisMaterial)
        lablender.text(name, (end[0] * 1.1, end[1] * 1.1, end[2] * 1.1 + 0.1), 0.3, axisMaterial)
lablender.camera((0, 0, 0), distance=size * 3.5 + 2, elevation=25, azimuth=35)
lablender.lights()
lablender.finish()
