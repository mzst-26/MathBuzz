#blender run file, a vetted template script reads params.json, the model never writes bpy code
import os


#the headless blender command, no user startup file, no add ons, no network, a failing script exits with 1
def buildCommand(action, params, workDir):
    paramsPath = os.path.join(workDir, "params.json")
    outDir = os.path.join(workDir, "out")
    return ["blender", "-b", "--factory-startup", "-noaudio", "--offline-mode", "--python-exit-code", "1",
            "-P", action["templateFile"], "--", paramsPath, outDir, action["templatesDir"],
            action.get("quality", "preview")]


#empty user folders so no add on or user script ever loads
def env(action, workDir):
    user = os.path.join(workDir, "blender-user")
    found = {}
    for name in ("config", "scripts", "datafiles"):
        folder = os.path.join(user, name)
        os.makedirs(folder, exist_ok=True)
        found["BLENDER_USER_" + name.upper()] = folder
    return found


#the blender install folder, read only in the sandbox
def readRoots(action):
    path = action.get("commands", {}).get("blender")
    if not path:
        return []
    real = os.path.realpath(path)
    marker = ".app" + os.sep
    if marker in real:
        return [real[:real.index(marker) + 4]]
    return [os.path.dirname(os.path.dirname(real))]


#problems the schema cannot see
def check(action, params):
    template = action.get("template")
    if template == "molecule" and params["preset"] == "none":
        count = len(params["atoms"])
        if count == 0:
            return ["give a preset or at least one atom"]
        for bond in params["bonds"]:
            if bond[0] >= count or bond[1] >= count or bond[0] == bond[1]:
                return [f"the bond {bond} must join two different atoms, counting from 0 to {count - 1}"]
            if len(bond) == 3 and bond[2] not in (1, 2, 3):
                return ["a bond order is 1, 2 or 3"]
    if template == "functionSurface" and len(params["markPoint"]) == 2:
        for value in params["markPoint"]:
            if abs(value) > params["range"]:
                return ["markPoint must lie inside the range of the surface"]
    if template == "bars3d":
        if len(params["rowLabels"]) > len(params["values"]):
            return ["there are more row labels than rows"]
    return []


#the still and the glb model
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in ("still.png", "model.glb"):
        path = os.path.join(out, name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            files.append(path)
    if not files:
        return {"files": [], "result": None, "error": "Blender made no image or model."}
    return {"files": files, "result": None}
