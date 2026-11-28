#tool outputs stored by the hash of what made them, each folder has a manifest of the files it may serve
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

#the file kinds a tool may produce and the mime type each is served with
mimeTypes = {
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
    ".jpg": "image/jpeg",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".glb": "model/gltf-binary",
    ".json": "application/json",
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".pdf": "application/pdf",
    ".dot": "text/plain; charset=utf-8",
    ".apkg": "application/octet-stream",
    ".zip": "application/zip",
    ".md": "text/markdown; charset=utf-8",
    ".canvas": "application/json",
    ".html": "text/html; charset=utf-8",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".epub": "application/epub+zip",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".ipynb": "application/json",
    ".mid": "audio/midi",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ly": "text/plain; charset=utf-8",
    ".typ": "text/plain; charset=utf-8",
    ".srt": "text/plain; charset=utf-8",
    ".sdf": "text/plain; charset=utf-8",
    ".xml": "application/xml",
    ".webp": "image/webp",
}
#videos may be bigger than other files
videoKinds = (".mp4", ".webm")
hashPattern = re.compile(r"^[0-9a-f]{64}$")
namePattern = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
megabyte = 1024 * 1024


#the mime type of a file name or None when it is not a kind we serve
def mimeFor(name):
    suffix = os.path.splitext(name)[1].lower()
    return mimeTypes.get(suffix)


#the sha256 of a file
def fileHash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(65536)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


#stores artefacts under data/artifacts/<hash>/ with a manifest.json
class ArtifactStore:

    def __init__(self, root, maxBytes=50 * megabyte, maxVideoBytes=200 * megabyte):
        self.root = Path(root)
        self.maxBytes = maxBytes
        self.maxVideoBytes = maxVideoBytes

    #the folder of one hash or None when the hash is not a real one
    def folder(self, hashText):
        if not isinstance(hashText, str) or not hashPattern.match(hashText):
            return None
        return self.root / hashText

    #the manifest of one hash or None
    def manifest(self, hashText):
        folder = self.folder(hashText)
        if folder is None:
            return None
        path = folder / "manifest.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    #the path of one file listed in the manifest, anything else gives None
    def filePath(self, hashText, name):
        manifest = self.manifest(hashText)
        if manifest is None:
            return None
        if not isinstance(name, str) or not namePattern.match(name):
            return None
        listed = False
        for item in manifest.get("files", []):
            if item.get("name") == name:
                listed = True
        if not listed:
            return None
        folder = self.folder(hashText).resolve()
        path = (folder / name).resolve()
        #a symlink or odd name must never point outside the folder
        if path.parent != folder or not path.is_file():
            return None
        return path

    #the reason a file is not kept or an empty text when it is fine
    def skipReason(self, path):
        name = Path(path).name
        if not namePattern.match(name):
            return "bad file name"
        if mimeFor(name) is None:
            return "file kind not served"
        if not os.path.isfile(path) or os.path.islink(path):
            return "not a plain file"
        size = os.path.getsize(path)
        limit = self.maxBytes
        if os.path.splitext(name)[1].lower() in videoKinds:
            limit = self.maxVideoBytes
        if size > limit:
            return f"too big ({size // megabyte} MB)"
        return ""

    #copy the files into the folder of a hash and write the manifest, an existing artefact is kept as it is
    def save(self, hashText, paths, meta, result=None):
        existing = self.manifest(hashText)
        if existing is not None:
            return existing
        folder = self.folder(hashText)
        if folder is None:
            return None
        self.root.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".tmp-", dir=self.root))
        files = []
        skipped = []
        seen = []
        for path in paths:
            name = Path(path).name
            reason = self.skipReason(path)
            if reason == "" and name in seen:
                reason = "duplicate name"
            if reason:
                skipped.append({"name": name[:100], "reason": reason})
                continue
            seen.append(name)
            target = staging / name
            shutil.copyfile(path, target)
            item = {"name": name, "size": target.stat().st_size, "mime": mimeFor(name), "sha256": fileHash(target)}
            files.append(item)
        manifest = {"hash": hashText, "createdAt": time.time(), "files": files, "skipped": skipped, "result": result}
        for key in meta:
            if key not in manifest:
                manifest[key] = meta[key]
        (staging / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), "utf-8")
        try:
            os.rename(staging, folder)
        except OSError:
            #another run saved the same hash first, its copy wins
            shutil.rmtree(staging, ignore_errors=True)
            again = self.manifest(hashText)
            if again is not None:
                return again
            return None
        return manifest
