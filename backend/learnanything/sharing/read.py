#reads and checks a course package without trusting anything in it
import hashlib
import json
import os
import stat
import zipfile

from ..core.schema import validate
from ..tools.artifacts import mimeFor
from . import common
from .common import ShareError
from .common import courseName
from .common import fingerprintOf
from .common import limits
from .common import manifestName
from .common import videoSuffixes
from .refs import checkReferences
from .schema import courseSchema
from .schema import manifestSchema
from .upgrade import currentSchema
from .upgrade import upgradeCourse

chunkSize = 64 * 1024


#a short line for a schema error
def errorLine(where, item):
    parts = []
    for part in item["loc"]:
        parts.append(str(part))
    path = ".".join(parts) or "top level"
    return f"{where}: {path} {item['msg']}"


#true when the entry name is one of the three allowed shapes
def nameAllowed(name):
    if name in (manifestName, courseName):
        return True
    return common.assetPattern.match(name) is not None


#the first problem of a zip entry or an empty text
def entryProblem(info):
    name = info.filename
    if "\\" in name or "\x00" in name or name.startswith("/") or ".." in name.split("/"):
        return f"Unsafe file name in the package: {name[:60]!r}"
    if info.is_dir():
        return f"The package contains a folder entry ({name[:60]!r}); only files are allowed"
    mode = (info.external_attr >> 16) & 0o170000
    if mode == stat.S_IFLNK:
        return f"The package contains a link ({name[:60]!r}); links are not allowed"
    if mode not in (0, stat.S_IFREG):
        return f"The package contains a special file ({name[:60]!r})"
    if info.flag_bits & 0x1:
        return f"The package contains an encrypted file ({name[:60]!r})"
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        return f"The package uses an unsupported compression for {name[:60]!r}"
    if not nameAllowed(name):
        return f"The package contains a file that is not part of a course ({name[:60]!r})"
    return ""


#counts the bytes read from a package so the limits hold even when a header lies
class Budget:

    def __init__(self):
        self.total = 0
        self.packed = 0

    #read one entry fully, or write it to a file, enforcing the limits on the bytes really read
    def readEntry(self, zf, info, cap, sink=None):
        read = 0
        parts = []
        with zf.open(info) as source:
            while True:
                block = source.read(chunkSize)
                if not block:
                    break
                read += len(block)
                self.total += len(block)
                if read > cap:
                    raise ShareError(f"The file {info.filename[:60]!r} is larger than the limit of "
                                     f"{cap // common.megabyte} MB")
                if self.total > limits["totalBytes"]:
                    raise ShareError("The package would unpack to more than "
                                     f"{limits['totalBytes'] // common.megabyte} MB")
                if read > limits["ratioFloor"] and read > limits["entryRatio"] * max(info.compress_size, 1):
                    raise ShareError(f"The file {info.filename[:60]!r} is compressed far more than normal data "
                                     "(possible zip bomb), import refused")
                if sink is None:
                    parts.append(block)
                else:
                    sink.write(block)
        self.packed += max(info.compress_size, 1)
        if self.total > limits["ratioFloor"] and self.total > limits["totalRatio"] * self.packed:
            raise ShareError("The package is compressed far more than normal data (possible zip bomb), import refused")
        return b"".join(parts)


#how deep and how big a parsed json value is, a nesting or node limit gives a message
def checkShape(value):
    stack = [(value, 1)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if depth > limits["depth"]:
            raise ShareError("course.json is nested too deeply")
        if nodes > limits["nodes"]:
            raise ShareError("course.json has too many values")
        if isinstance(item, dict):
            for key in item:
                stack.append((item[key], depth + 1))
        elif isinstance(item, list):
            for entry in item:
                stack.append((entry, depth + 1))
        elif isinstance(item, str) and "\x00" in item:
            raise ShareError("course.json contains a NUL character")


#refuse the json constants python accepts that are not json
def badConstant(name):
    raise ValueError(name)


#parse json bytes, a clear error on bad input
def parseJson(data, name):
    try:
        text = data.decode("utf-8")
        value = json.loads(text, parse_constant=badConstant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ShareError(f"{name} is not valid JSON") from None
    return value


#open a zip and list its entries after the structural checks
def openZip(path):
    try:
        size = os.path.getsize(path)
    except OSError:
        raise ShareError("The package file could not be read", 404) from None
    if size > limits["packageBytes"]:
        raise ShareError(f"The package is larger than the limit of {limits['packageBytes'] // common.megabyte} MB", 413)
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ShareError("This file is not a course package (it is not a valid zip file)") from None
    infos = zf.infolist()
    if len(infos) > limits["entries"]:
        zf.close()
        raise ShareError(f"The package has more than {limits['entries']} files")
    seen = set()
    for info in infos:
        problem = entryProblem(info)
        if problem:
            zf.close()
            raise ShareError(problem)
        if info.filename in seen:
            zf.close()
            raise ShareError(f"The package lists the file {info.filename[:60]!r} twice")
        seen.add(info.filename)
    return zf, infos


#check the manifest and its versions, returns the clean manifest
def readManifest(zf, infos, budget):
    info = None
    for item in infos:
        if item.filename == manifestName:
            info = item
    if info is None:
        raise ShareError("The package has no manifest.json, so it is not a Learn Anything course")
    data = budget.readEntry(zf, info, limits["manifestBytes"])
    raw = parseJson(data, manifestName)
    if not isinstance(raw, dict) or raw.get("format") != common.formatName:
        raise ShareError("This file is not a Learn Anything course package (wrong format name)")
    if isinstance(raw.get("packageVersion"), int) and raw["packageVersion"] > common.packageVersion:
        raise ShareError(f"This package uses layout version {raw['packageVersion']}, newer than this app reads "
                         f"(version {common.packageVersion}). Update Learn Anything and try again.")
    if isinstance(raw.get("schemaVersion"), int) and raw["schemaVersion"] > common.schemaVersion:
        raise ShareError(f"This course uses schema version {raw['schemaVersion']}, newer than this app reads "
                         f"(version {common.schemaVersion}). Update Learn Anything and try again.")
    clean, errors = validate(manifestSchema, raw)
    if errors:
        lines = []
        for item in errors[:8]:
            lines.append(errorLine("manifest.json", item))
        raise ShareError("The manifest is not valid", 422, lines)
    return clean


#the entries listed by the manifest must be exactly the entries of the zip
def checkListing(manifest, infos):
    listed = {}
    for item in manifest["files"]:
        if item["path"] in listed:
            raise ShareError(f"The manifest lists {item['path'][:60]!r} twice")
        if not nameAllowed(item["path"]) or item["path"] == manifestName:
            raise ShareError(f"The manifest lists a file that is not allowed ({item['path'][:60]!r})")
        listed[item["path"]] = item
    present = set()
    for info in infos:
        if info.filename != manifestName:
            present.add(info.filename)
    problems = []
    for name in sorted(present - set(listed)):
        problems.append(f"In the package but not in the manifest {name[:70]}")
    for name in sorted(set(listed) - present):
        problems.append(f"In the manifest but missing from the package {name[:70]}")
    if courseName not in listed:
        problems.append("The manifest does not list course.json")
    if problems:
        raise ShareError("The package contents do not match its manifest", 422, problems)
    for name in listed:
        match = common.assetPattern.match(name)
        if match and match.group(1) != listed[name]["sha256"]:
            raise ShareError(f"The asset name {name[:80]!r} does not match its hash in the manifest")
        if match and (os.path.splitext(name)[1].lower() in videoSuffixes or mimeFor(name) is None):
            raise ShareError(f"The package contains a file type that is not allowed ({name[:80]!r})")
    return listed


#read the package at a path, checks everything and returns a result dict, stageDir receives the verified assets
def readPackage(path, stageDir=None):
    zf, infos = openZip(path)
    try:
        budget = Budget()
        manifest = readManifest(zf, infos, budget)
        listed = checkListing(manifest, infos)
        byName = {}
        for info in infos:
            byName[info.filename] = info
        bad = []
        courseData = None
        for name in sorted(listed):
            item = listed[name]
            cap = limits["courseBytes"] if name == courseName else limits["fileBytes"]
            if item["size"] > cap:
                raise ShareError(f"The manifest says {name[:70]!r} is larger than the limit")
            if name == courseName:
                courseData = budget.readEntry(zf, byName[name], cap)
                got = common.sha256Bytes(courseData)
                size = len(courseData)
            else:
                got, size = copyAsset(zf, byName[name], cap, budget, stageDir)
            if got != item["sha256"] or size != item["size"]:
                bad.append(f"{name[:70]} was changed after the package was made (hash or size does not match)")
        if bad:
            raise ShareError("The package failed its integrity check", 422, bad)
        if fingerprintOf(manifest["files"]) != manifest.get("fingerprint", fingerprintOf(manifest["files"])):
            raise ShareError("The package fingerprint does not match its file list")
    finally:
        zf.close()
    raw = parseJson(courseData, courseName)
    checkShape(raw)
    if not isinstance(raw, dict):
        raise ShareError("course.json must be an object")
    version = raw.get("schemaVersion")
    if version != manifest["schemaVersion"]:
        raise ShareError("course.json and the manifest disagree about the schema version")
    upgraded = []
    if version < currentSchema():
        raw, upgraded = upgradeCourse(raw, version)
    clean, errors = validate(courseSchema, raw)
    if errors:
        lines = []
        for item in errors[:10]:
            lines.append(errorLine(courseName, item))
        raise ShareError("The course content is not valid", 422, lines)
    problems = checkReferences(clean, manifest)
    if problems:
        raise ShareError("The course content is inconsistent", 422, problems[:20])
    return {"manifest": manifest, "course": clean, "upgradedFrom": version if upgraded else None,
            "size": os.path.getsize(path)}


#verify one asset while copying it to the stage folder, returns its hash and size
def copyAsset(zf, info, cap, budget, stageDir):
    digest = hashlib.sha256()
    size = 0
    sink = None
    target = None
    if stageDir is not None:
        match = common.assetPattern.match(info.filename)
        target = os.path.join(stageDir, match.group(1) + "." + match.group(2))
        sink = open(target, "wb")
    try:
        reader = HashSink(digest, sink)
        budget.readEntry(zf, info, cap, reader)
        size = reader.size
    finally:
        if sink is not None:
            sink.close()
    return digest.hexdigest(), size


#a file like object that hashes what is written to it and passes it on
class HashSink:

    def __init__(self, digest, sink):
        self.digest = digest
        self.sink = sink
        self.size = 0

    def write(self, block):
        self.digest.update(block)
        self.size += len(block)
        if self.sink is not None:
            self.sink.write(block)
