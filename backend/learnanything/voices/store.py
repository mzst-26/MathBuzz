#where the server voices keep their files, models/<engine>/ with a lock.json, and how those files are checked
import hashlib
import json
import os
import re
import stat

from .base import EngineError

lockName = "lock.json"
lockMaxBytes = 1000000
relPathPattern = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*(?:/[A-Za-z0-9_][A-Za-z0-9._-]*)*$")
voiceIdPattern = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
shaPattern = re.compile(r"[0-9a-f]{64}")
blockSize = 1 << 20


#the folder of one engine
def engineDir(dataDir, engine):
    return dataDir / "models" / engine


#a relative path of plain names, never leaving the folder
def safeRel(rel):
    if not relPathPattern.match(rel) or len(rel) > 200:
        return False
    return ".." not in rel.split("/")


#the lstat of a regular file that is not a link, else None
def regular(path):
    try:
        info = os.lstat(path)
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return info


#true for a real folder, not a link to one
def realDir(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode)


#true when f resolves to a place inside folder d
def inside(d, f):
    try:
        return f.resolve(strict=True).is_relative_to(d.resolve(strict=True))
    except (OSError, RuntimeError, ValueError):
        return False


#the sha256 of a file, read without following a link
def sha256File(path):
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        block = f.read(blockSize)
        while block:
            digest.update(block)
            block = f.read(blockSize)
    return digest.hexdigest()


#true when one files entry of a lock has a safe path, an int size and a sha256
def goodLockEntry(rel, meta):
    if not isinstance(rel, str) or not safeRel(rel) or not isinstance(meta, dict):
        return False
    if not isinstance(meta.get("size"), int):
        return False
    return shaPattern.fullmatch(str(meta.get("sha256", ""))) is not None


#the lock.json of a folder when it is a sane one, else None
def readLock(d):
    path = d / lockName
    info = regular(path)
    if not realDir(d) or info is None or info.st_size > lockMaxBytes:
        return None
    try:
        lock = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(lock, dict) or not isinstance(lock.get("files"), dict):
        return None
    for rel in lock["files"]:
        if not goodLockEntry(rel, lock["files"][rel]):
            return None
    return lock


#the lock and an empty reason when every locked file is there with its locked size, else None and why
def statusFiles(d, required):
    lock = readLock(d)
    if lock is None:
        return None, "not installed"
    files = lock["files"]
    for rel in required:
        if rel not in files:
            return None, f"the install is incomplete ({rel} missing)"
    for rel in files:
        path = d / rel
        info = regular(path)
        if info is None or not inside(d, path):
            return None, f"{rel} is missing"
        if info.st_size != files[rel]["size"]:
            return None, f"{rel} has changed size since it was installed"
    return lock, ""


#hash every locked file again before a model loads, any difference stops the load
def verifyFiles(d, required):
    lock, why = statusFiles(d, required)
    if lock is None:
        #rule 0: the engines contract reports load problems as EngineError, the runner shows the text
        raise EngineError(f"Voice files {why}.")
    for rel in lock["files"]:
        if sha256File(d / rel) != lock["files"][rel]["sha256"]:
            #rule 0: the same EngineError contract, a changed file never reaches the native runtime
            raise EngineError(f"{rel} does not match the checksum recorded when it was installed. "
                              "Run the voice install again.")
    return lock


#the voices of a lock whose files are locked, so checked, with safe ids
def lockedVoices(lock, d):
    out = []
    for voice in lock.get("voices") or []:
        if not isinstance(voice, dict):
            continue
        voiceId = str(voice.get("id", ""))
        rel = str(voice.get("file", ""))
        if voiceIdPattern.match(voiceId) and rel in lock["files"] and (d / rel).is_file():
            out.append(voice)
    return out
