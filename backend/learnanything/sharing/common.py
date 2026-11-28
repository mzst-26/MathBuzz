#shared names, limits and helpers of the course package code
import hashlib
import json
import re

formatName = "learn-anything.course"
#the newest layout of the package and the newest meaning of course.json this app writes and reads
packageVersion = 1
schemaVersion = 1
appName = "learn-anything"
appVersion = "4.0"
manifestName = "manifest.json"
courseName = "course.json"
megabyte = 1024 * 1024
#limits of an imported package, measured on the bytes really read
limits = {
    "packageBytes": 256 * megabyte,
    "entries": 2000,
    "totalBytes": 512 * megabyte,
    "fileBytes": 100 * megabyte,
    "courseBytes": 32 * megabyte,
    "manifestBytes": megabyte,
    "entryRatio": 200,
    "totalRatio": 100,
    "ratioFloor": megabyte,
    "depth": 40,
    "nodes": 3000000,
}
assetPattern = re.compile(r"^assets/([0-9a-f]{64})\.([a-z0-9]{1,8})$")
hashPattern = re.compile(r"^[0-9a-f]{64}$")
uuidPattern = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
#video files are never part of a course package
videoSuffixes = (".mp4", ".webm")


#a problem with a package or a request, with a status for the api and a list of plain problem lines
class ShareError(Exception):

    def __init__(self, message, status=422, problems=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.problems = problems or []


#the sha256 of some bytes
def sha256Bytes(data):
    return hashlib.sha256(data).hexdigest()


#json text of a value, the same bytes every time for the same value
def canonicalJson(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


#a safe file name stem made of the title
def slugOf(title):
    text = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")
    if text == "":
        text = "course"
    return text[:40].strip("-") or "course"


#the fingerprint of a list of file records, shown to people so they can compare it
def fingerprintOf(files):
    lines = []
    for item in files:
        lines.append(item["path"] + ":" + item["sha256"])
    lines.sort()
    return sha256Bytes("\n".join(lines).encode("utf-8"))
