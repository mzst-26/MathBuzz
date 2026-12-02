#the obsidian worker, it runs a template to get the notes, writes vault.zip and copies the notes into the export folder
import importlib.util
import json
import os
import shutil
import sys
import zipfile

#the most notes and bytes one vault may have
maxFiles = 400
maxBytes = 8 * 1024 * 1024
#a fixed time so the same notes always give the same zip
zipTime = (2026, 1, 1, 0, 0, 0)


#load a template file by path
def loadTemplate(path):
    spec = importlib.util.spec_from_file_location("template", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#true when every part of a relative path is a plain name
def plainPath(path):
    for part in path.split("/"):
        if part in ("", ".", "..") or part.startswith("."):
            return False
    return True


#write the zip of the notes and the attachments
def writeZip(plan, outDir):
    path = os.path.join(outDir, "vault.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for item in plan["files"]:
            info = zipfile.ZipInfo(item["path"], zipTime)
            z.writestr(info, item["text"].encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for item in plan["attachments"]:
            info = zipfile.ZipInfo(item["path"], zipTime)
            with open(item["source"], "rb") as f:
                z.writestr(info, f.read(), compress_type=zipfile.ZIP_DEFLATED)
    return path


#copy the notes into a folder under the export root, nothing outside the root is ever written
def exportFiles(plan, root, relative):
    base = os.path.realpath(os.path.join(root, *relative.split("/")))
    rootReal = os.path.realpath(root)
    if base != rootReal and not base.startswith(rootReal + os.sep):
        raise ValueError("exportTo leaves the export folder")
    os.makedirs(base, exist_ok=True)
    for item in plan["files"]:
        target = os.path.join(base, *item["path"].split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.islink(target):
            raise ValueError("a link is in the way: " + item["path"])
        with open(target, "w", encoding="utf-8") as f:
            f.write(item["text"])
    for item in plan["attachments"]:
        target = os.path.join(base, *item["path"].split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(item["source"], target)
    return base


#run the template, write the zip, optionally export, and write result.json
def main(argv):
    paramsPath = argv[1]
    templatePath = argv[2]
    outDir = argv[3]
    sys.path.insert(0, os.path.dirname(templatePath))
    import vaultkit
    with open(paramsPath, encoding="utf-8") as f:
        params = json.load(f)
    module = loadTemplate(templatePath)
    media = vaultkit.loadMedia(os.path.dirname(paramsPath))
    plan = module.build(params, vaultkit, media)
    total = 0
    for item in plan["files"]:
        total += len(item["text"])
        if not plainPath(item["path"]):
            sys.stderr.write("Error: a note path is not allowed: " + item["path"] + "\n")
            return 2
    if len(plan["files"]) == 0 or len(plan["files"]) > maxFiles or total > maxBytes:
        sys.stderr.write("Error: the vault has no notes or is too big\n")
        return 2
    writeZip(plan, outDir)
    exported = ""
    relative = params.get("exportTo", "")
    if relative:
        root = os.environ.get("LA_EXPORT_ROOT", "")
        if not root:
            sys.stderr.write("Error: there is no export folder\n")
            return 2
        try:
            exported = exportFiles(plan, root, relative)
        except (OSError, ValueError) as error:
            sys.stderr.write("Error: the export failed: " + str(error)[:200] + "\n")
            return 2
    paths = []
    for item in plan["files"]:
        paths.append(item["path"])
    for item in plan["attachments"]:
        paths.append(item["path"])
    result = {"notes": len(plan["files"]), "paths": paths, "exportedTo": exported, "zip": "vault.zip"}
    with open(os.path.join(outDir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
