#writes a course package, a zip with a manifest, course.json and the asset files
import json
import os
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

from ..core.ids import newId
from ..core.ids import now
from ..tools.artifacts import ArtifactStore
from .build import CourseBuilder
from .common import ShareError
from .common import appName
from .common import appVersion
from .common import courseName
from .common import fingerprintOf
from .common import limits
from .common import manifestName
from .common import packageVersion
from .common import schemaVersion
from .common import sha256Bytes
from .common import slugOf

#the date every entry gets so the same content always gives the same bytes
fixedTime = (1980, 1, 1, 0, 0, 0)
#exports older than this many seconds are removed when a new one is made
keepSeconds = 24 * 3600


#the folder exports are written to
def exportFolder(dataDir):
    folder = Path(dataDir) / "exports"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


#remove old export files
def sweepExports(folder):
    limit = time.time() - keepSeconds
    for item in folder.iterdir():
        if item.suffix == ".lacourse" and item.stat().st_mtime < limit:
            item.unlink(missing_ok=True)


#add one file to the zip with a fixed date and plain file permissions
def addEntry(zf, name, data):
    info = zipfile.ZipInfo(name, fixedTime)
    #rule 0: zipfile names these attributes
    info.compress_type = zipfile.ZIP_DEFLATED
    #rule 0: zipfile names these attributes
    info.external_attr = 0o100644 << 16
    zf.writestr(info, data)


#the course id of a space, made once and then kept so the same course keeps its id
def courseIdOf(db, spaceId):
    row = db.one("SELECT course_id FROM course_ids WHERE space_id=?", (spaceId,))
    if row is not None:
        return row["course_id"]
    courseId = str(uuid.uuid4())
    db.execute("INSERT INTO course_ids(space_id, course_id, created_at) VALUES (?,?,?)", (spaceId, courseId, now()))
    return courseId


#export a course, returns the path of the new package file
def exportCourse(db, dataDir, spaceId, partial=False):
    store = ArtifactStore(Path(dataDir) / "artifacts")
    builder = CourseBuilder(db, store, spaceId, partial)
    course = builder.build()
    courseBytes = json.dumps(course, ensure_ascii=False, sort_keys=True, indent=1).encode("utf-8")
    if len(courseBytes) > limits["courseBytes"]:
        raise ShareError("The course text is too large to share as one package", 413)
    records = [{"path": courseName, "sha256": sha256Bytes(courseBytes), "size": len(courseBytes), "kind": "course"}]
    total = len(courseBytes)
    for digest in sorted(builder.assets):
        path = builder.assets[digest]
        suffix = os.path.splitext(str(path))[1].lower()
        size = os.path.getsize(path)
        total += size
        records.append({"path": f"assets/{digest}{suffix}", "sha256": digest, "size": size,
                        "kind": "asset"})
    if total > limits["totalBytes"] or len(records) + 1 > limits["entries"]:
        raise ShareError("The course has too many or too large files to share as one package", 413)
    counts = countsOf(course, builder.assets)
    manifest = {"format": "learn-anything.course", "packageVersion": packageVersion, "schemaVersion": schemaVersion,
                "courseId": courseIdOf(db, spaceId), "title": course["course"]["title"], "createdAt": now(),
                "createdWith": {"app": appName, "version": appVersion}, "counts": counts,
                "warnings": builder.warnings[:50], "fingerprint": fingerprintOf(records), "files": records}
    folder = exportFolder(dataDir)
    sweepExports(folder)
    target = folder / f"{slugOf(course['course']['title'])}-{newId()[:6]}.lacourse"
    handle, tempPath = tempfile.mkstemp(prefix=".tmp-", suffix=".lacourse", dir=folder)
    os.close(handle)
    try:
        with zipfile.ZipFile(tempPath, "w") as zf:
            addEntry(zf, manifestName, json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
            addEntry(zf, courseName, courseBytes)
            for item in records[1:]:
                with open(builder.assets[item["sha256"]], "rb") as f:
                    addEntry(zf, item["path"], f.read())
        os.replace(tempPath, target)
    finally:
        if os.path.exists(tempPath):
            os.unlink(tempPath)
    db.execute("INSERT INTO course_exports(id, space_id, course_id, fingerprint, size, exported_at) "
               "VALUES (?,?,?,?,?,?)", (newId(), spaceId, manifest["courseId"], manifest["fingerprint"],
                                        os.path.getsize(target), now()))
    return str(target)


#how much content a course holds
def countsOf(course, assets):
    sections = 0
    steps = 0
    for unit in course["units"]:
        for sec in unit["page"].get("sections", []):
            sections += 1
            steps += len(sec.get("steps", []))
    return {"units": len(course["units"]), "sections": sections, "steps": steps,
            "exercises": len(course["exercises"]), "questions": len(course["questions"]),
            "concepts": len(course["concepts"]), "assets": len(assets)}
