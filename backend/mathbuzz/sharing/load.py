#imports a course package into the database, all or nothing
import os
import shutil
import tempfile
from pathlib import Path

from ..tools.artifacts import ArtifactStore
from .common import ShareError
from .read import readPackage
from .rows import writeCourseRows


#the mode text split into its kind and target space
def parseMode(mode):
    if mode == "copy":
        return "copy", ""
    if isinstance(mode, str) and mode.startswith("replace:") and len(mode) > 8:
        return "replace", mode[8:]
    raise ShareError("Choose how to import the course: copy, or replace:<course id>", 422)


#place the artifact files of a course in the store, the folders this import made new are added to made
def placeArtifacts(store, course, stage, made):
    byHash = {}
    for name in os.listdir(stage):
        if "." in name and not name.startswith("."):
            byHash[name.split(".")[0]] = os.path.join(stage, name)
    for art in course["artifacts"]:
        if store.manifest(art["id"]) is not None:
            continue
        paths = []
        folder = Path(tempfile.mkdtemp(prefix=".named-", dir=stage))
        for f in art["files"]:
            source = byHash.get(f["sha256"])
            if source is None:
                raise ShareError(f"An artifact file is missing from the package ({f['name'][:40]})")
            target = folder / f["name"]
            shutil.copyfile(source, target)
            paths.append(str(target))
        saved = store.save(art["id"], paths, {"imported": True})
        if saved is None:
            raise ShareError("An artifact could not be stored")
        made.append(store.folder(art["id"]))


#import a package, mode is copy or replace followed by a colon and the id of the course to replace
def importCourse(db, dataDir, path, mode):
    kind, target = parseMode(mode)
    if kind == "replace" and db.one("SELECT id FROM spaces WHERE id=?", (target,)) is None:
        raise ShareError("The course to replace was not found", 404)
    tmpRoot = Path(dataDir) / "tmp"
    tmpRoot.mkdir(parents=True, exist_ok=True)
    stage = tempfile.mkdtemp(prefix="import-", dir=tmpRoot)
    made = []
    try:
        result = readPackage(path, stage)
        course = result["course"]
        store = ArtifactStore(Path(dataDir) / "artifacts")
        try:
            with db.tx() as conn:
                summary = writeCourseRows(conn, result, kind, target)
                placeArtifacts(store, course, stage, made)
        except BaseException:
            for folder in made:
                shutil.rmtree(folder, ignore_errors=True)
            raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return summary
