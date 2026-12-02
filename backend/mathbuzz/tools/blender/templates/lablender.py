#shared helpers for the blender templates, params, materials, shapes, camera, lights, render and glb export
import json
import math
import os
import sys

import bpy

#colours of the elements for ball and stick models, cpk style
elementColours = {"H": "#f1f5f9", "C": "#334155", "N": "#2563eb", "O": "#dc2626", "S": "#eab308", "P": "#f97316",
                  "Cl": "#16a34a", "Na": "#7c3aed", "F": "#22c55e", "Br": "#9a3412", "I": "#6d28d9"}
elementSizes = {"H": 0.25, "C": 0.38, "N": 0.36, "O": 0.35, "S": 0.45, "P": 0.45, "Cl": 0.45, "Na": 0.5,
                "F": 0.33, "Br": 0.5, "I": 0.55}


#the arguments after the double dash, params path, out folder, templates folder and quality
def runArgs():
    argv = sys.argv
    rest = argv[argv.index("--") + 1:]
    return {"params": rest[0], "out": rest[1], "templates": rest[2], "quality": rest[3]}


#the params of this run
def loadParams():
    with open(runArgs()["params"], encoding="utf-8") as f:
        return json.load(f)


#blender property names are snake case, so they are set from a dict of names and values
def setProps(thing, values):
    for name in values:
        setattr(thing, name, values[name])


#a hex colour as an rgba tuple
def rgba(hexText, alpha=1.0):
    text = hexText.lstrip("#")
    r = int(text[0:2], 16) / 255.0
    g = int(text[2:4], 16) / 255.0
    b = int(text[4:6], 16) / 255.0
    return (r, g, b, alpha)


#an empty scene without the default cube, camera and light
def resetScene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.color = (0.95, 0.96, 0.98)
    if world.node_tree is None:
        setProps(world, {"use_nodes": True})
    background = world.node_tree.nodes.get("Background")
    if background is not None:
        setProps(background.inputs[0], {"default_value": (0.95, 0.96, 0.98, 1.0)})
        setProps(background.inputs[1], {"default_value": 0.8})
    return scene


#a material with one colour, used by workbench, eevee and the glb export
def material(name, hexText, roughness=0.5, metallic=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    colour = rgba(hexText, alpha)
    setProps(mat, {"diffuse_color": colour})
    if mat.node_tree is None:
        setProps(mat, {"use_nodes": True})
    shader = mat.node_tree.nodes.get("Principled BSDF")
    if shader is not None:
        setProps(shader.inputs["Base Color"], {"default_value": (colour[0], colour[1], colour[2], 1.0)})
        setProps(shader.inputs["Roughness"], {"default_value": roughness})
        setProps(shader.inputs["Metallic"], {"default_value": metallic})
        if alpha < 1.0:
            setProps(shader.inputs["Alpha"], {"default_value": alpha})
    return mat


#give the active object a material and smooth shading, then return it
def finishObject(mat, smooth=True):
    obj = bpy.context.active_object
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        bpy.ops.object.shade_smooth()
    return obj


#a sphere
def sphere(location, radius, mat, segments=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=segments,
                                         ring_count=max(8, segments // 2))
    return finishObject(mat)


#a box with a size along each axis
def box(location, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = finishObject(mat, smooth=False)
    obj.scale = size
    return obj


#the rotation that turns the z axis to point from a to b, and the distance
def aimRotation(a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    dz = b[2] - a[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-9:
        return (0.0, 0.0, 0.0), 0.0
    theta = math.acos(max(-1.0, min(1.0, dz / length)))
    phi = math.atan2(dy, dx)
    return (0.0, theta, phi), length


#a cylinder from point a to point b
def rod(a, b, radius, mat, vertices=16):
    rotation, length = aimRotation(a, b)
    if length < 1e-9:
        return None
    middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, location=middle, rotation=rotation,
                                        vertices=vertices)
    return finishObject(mat)


#an arrow from a to b, a rod with a cone head
def arrow(a, b, radius, mat):
    rotation, length = aimRotation(a, b)
    if length < 1e-6:
        return None
    head = min(length * 0.35, radius * 6)
    t = (length - head) / length
    neck = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)
    rod(a, neck, radius, mat, 12)
    middle = ((neck[0] + b[0]) / 2, (neck[1] + b[1]) / 2, (neck[2] + b[2]) / 2)
    bpy.ops.mesh.primitive_cone_add(radius1=radius * 2.5, radius2=0.0, depth=head, location=middle, rotation=rotation,
                                    vertices=16)
    return finishObject(mat)


#a flat text label turned into a mesh so the glb has it too
def text(body, location, size, mat, facing=(math.radians(70), 0.0, 0.0)):
    bpy.ops.object.text_add(location=location, rotation=facing)
    obj = bpy.context.active_object
    obj.data.body = str(body)[:60]
    obj.data.size = size
    setProps(obj.data, {"align_x": "CENTER", "align_y": "CENTER"})
    if mat is not None:
        obj.data.materials.append(mat)
    bpy.ops.object.convert(target="MESH")
    return bpy.context.active_object


#a mesh from vertices and faces
def meshObject(name, vertices, faces, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        mesh.materials.append(mat)
    if smooth:
        for polygon in mesh.polygons:
            setProps(polygon, {"use_smooth": True})
    return obj


#an empty at a point, the camera and the sun look at it
def target(location):
    bpy.ops.object.empty_add(location=location)
    return bpy.context.active_object


#make an object always face the target
def lookAt(obj, goal):
    constraint = obj.constraints.new(type="TRACK_TO")
    constraint.target = goal
    setProps(constraint, {"track_axis": "TRACK_NEGATIVE_Z", "up_axis": "UP_Y"})


#a camera at a distance, height angle and turn angle around a centre
def camera(centre=(0, 0, 0), distance=10.0, elevation=30.0, azimuth=40.0, lens=50.0):
    up = math.radians(elevation)
    turn = math.radians(azimuth)
    location = (centre[0] + distance * math.cos(up) * math.sin(turn),
                centre[1] - distance * math.cos(up) * math.cos(turn),
                centre[2] + distance * math.sin(up))
    bpy.ops.object.camera_add(location=location)
    cam = bpy.context.active_object
    cam.data.lens = lens
    lookAt(cam, target(centre))
    bpy.context.scene.camera = cam
    return cam


#a sun and a soft fill light
def lights(centre=(0, 0, 0)):
    goal = target(centre)
    bpy.ops.object.light_add(type="SUN", location=(6, -6, 10))
    sun = bpy.context.active_object
    sun.data.energy = 3.0
    lookAt(sun, goal)
    bpy.ops.object.light_add(type="AREA", location=(-6, -4, 6))
    fill = bpy.context.active_object
    fill.data.energy = 300.0
    fill.data.size = 6.0
    lookAt(fill, goal)


#the eevee engine id, it was BLENDER_EEVEE_NEXT in blender 4.2 to 4.x and BLENDER_EEVEE before and after
def eeveeName():
    names = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if name in names:
            return name
    return "BLENDER_WORKBENCH"


#render settings, workbench at half size for a preview and eevee for a final still
def setupRender(quality):
    scene = bpy.context.scene
    setProps(scene.render, {"resolution_x": 1280, "resolution_y": 720, "resolution_percentage": 100})
    setProps(scene.render.image_settings, {"file_format": "PNG"})
    if quality == "final":
        scene.render.engine = eeveeName()
        return
    setProps(scene.render, {"resolution_percentage": 60, "engine": "BLENDER_WORKBENCH"})
    shading = scene.display.shading
    setProps(shading, {"light": "STUDIO", "color_type": "MATERIAL", "show_shadows": True, "show_cavity": True})


#render the png still and export the glb model into the out folder
def finish():
    args = runArgs()
    setupRender(args["quality"])
    scene = bpy.context.scene
    scene.render.filepath = os.path.join(args["out"], "still.png")
    bpy.ops.render.render(write_still=True)
    glbPath = os.path.join(args["out"], "model.glb")
    bpy.ops.export_scene.gltf(filepath=glbPath, export_format="GLB", export_apply=True, export_cameras=False,
                              export_lights=False)
