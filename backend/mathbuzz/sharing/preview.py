#the preview of a package before import, what it holds, the result of the checks and what it would clash with
from .common import ShareError
from .read import readPackage


#the spaces of this app that look like the course in a package
def conflictsOf(db, manifest):
    found = []
    seen = set()
    rows = db.all("SELECT s.id, s.title, c.course_id FROM spaces s LEFT JOIN course_ids c ON c.space_id = s.id "
                  "ORDER BY s.updated_at DESC")
    for row in rows:
        reasons = []
        if row["course_id"] == manifest["courseId"]:
            reasons.append("same course id")
        if row["title"].strip().lower() == manifest["title"].strip().lower():
            reasons.append("same title")
        if reasons and row["id"] not in seen:
            seen.add(row["id"])
            found.append({"spaceId": row["id"], "title": row["title"], "reasons": reasons})
    return found


#the facts shown to the person before they import
def previewOf(db, result):
    manifest = result["manifest"]
    course = result["course"]
    units = []
    for unit in course["units"]:
        units.append({"title": unit["title"], "sections": len(unit["page"].get("sections", []))})
    preview = {
        "title": course["course"]["title"], "description": course["course"]["description"],
        "level": course["course"]["level"], "subject": course["course"]["subject"],
        "courseId": manifest["courseId"], "createdAt": manifest.get("createdAt"),
        "createdWith": manifest.get("createdWith", {}), "packageVersion": manifest["packageVersion"],
        "schemaVersion": manifest["schemaVersion"], "upgradedFrom": result["upgradedFrom"],
        "counts": manifest.get("counts", {}), "units": units, "warnings": manifest.get("warnings", []),
        "fingerprint": manifest["fingerprint"], "size": result["size"],
        "verification": {"files": len(manifest["files"]), "hashesOk": True, "schemaOk": True, "linksOk": True},
        "conflicts": [],
    }
    if db is not None:
        preview["conflicts"] = conflictsOf(db, manifest)
    return preview


#inspect a package file, never writes anything, returns ok with a preview or ok false with plain error lines
def inspectPackage(path, db=None):
    try:
        result = readPackage(path)
    except ShareError as error:
        lines = [error.message]
        lines.extend(error.problems)
        return {"ok": False, "errors": lines}
    return {"ok": True, "preview": previewOf(db, result)}
