#downloads from Hugging Face at a pinned commit, every file checked against the hash the hub publishes for it
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from .store import lockName
from .store import realDir
from .store import regular
from .store import safeRel
from .store import sha256File

hubUrl = "https://huggingface.co"
apiMax = 30000000
blockSize = 1 << 20
commitPattern = re.compile(r"[0-9a-f]{40}")
shaPattern = re.compile(r"[0-9a-f]{64}")


#an install step failed, the message is shown to the student
class InstallError(RuntimeError):
    pass


#fetch a url into the file out with curl, https only and size capped, an argument list and never a shell
def download(url, out, maxBytes, quiet=False):
    if not shutil.which("curl"):
        #rule 0: installers stop with InstallError, the command line prints the message
        raise InstallError("curl is needed to download the voice.")
    cmd = ["curl", "-L", "--fail", "--proto", "=https", "--proto-redir", "=https", "--retry", "3",
           "--max-filesize", str(maxBytes), "-o", str(out)]
    if quiet:
        cmd.append("-sS")
    else:
        cmd.append("--progress-bar")
    cmd.append(url)
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        text = f"Download failed (curl exit {result.returncode}): {url}. Check your connection and retry."
        #rule 0: the same InstallError contract
        raise InstallError(text)


#the git content hash of a file, as Hugging Face reports it for small files
def gitBlobSha1(path, size):
    digest = hashlib.sha1(f"blob {size}\0".encode())
    with path.open("rb") as f:
        block = f.read(blockSize)
        while block:
            digest.update(block)
            block = f.read(blockSize)
    return digest.hexdigest()


#a new empty temporary file of our own in folder d, a planted link is never written through
def tempIn(d, name):
    prefix = "." + name.replace("/", "_") + "."
    fd, path = tempfile.mkstemp(dir=d, prefix=prefix, suffix=".part")
    os.close(fd)
    return Path(path)


#delete a file if it is there
def dropFile(path):
    if path is None:
        return
    try:
        os.unlink(path)
    except OSError:
        return


#write bytes through a new temporary file and os.replace, never through a link
def writeAtomic(path, data):
    tmp = tempIn(path.parent, path.name)
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except BaseException:
        dropFile(tmp)
        raise


#make the engine folder and its sub folders, refusing links
def destDirs(dest, subdirs=("voices",)):
    folders = [dest]
    for sub in subdirs:
        folders.append(dest / sub)
    for folder in folders:
        if os.path.islink(folder):
            #rule 0: the same InstallError contract
            raise InstallError(f"{folder} is a symbolic link; refusing to write the voice through it.")
        folder.mkdir(parents=True, exist_ok=True)
        if not realDir(folder):
            #rule 0: the same InstallError contract
            raise InstallError(f"{folder} is not a folder.")


#one file of a repo at a commit, sha256 for large files and the git blob hash for small ones
class Remote:

    def __init__(self, repo, rev, path, size, sha256, blob):
        self.repo = repo
        self.rev = rev
        self.path = path
        self.size = size
        self.sha256 = sha256
        self.blob = blob

    def url(self):
        return f"{hubUrl}/{self.repo}/resolve/{self.rev}/{quote(self.path)}"


#one sibling of the hub answer as a Remote, None when it is not usable
def remoteOf(repo, rev, sibling):
    if not isinstance(sibling, dict):
        return None
    path = sibling.get("rfilename") or sibling.get("path")
    if not isinstance(path, str) or not safeRel(path):
        return None
    lfs = sibling.get("lfs")
    if not isinstance(lfs, dict):
        lfs = None
    sha = None
    size = sibling.get("size")
    if lfs is not None:
        sha = lfs.get("sha256") or lfs.get("oid")
        size = lfs.get("size", size)
    blob = sibling.get("blobId") or sibling.get("oid")
    if sha is not None and not shaPattern.fullmatch(str(sha)):
        return None
    if blob is not None and not commitPattern.fullmatch(str(blob)):
        blob = None
    if not isinstance(size, int) or (sha is None and blob is None):
        return None
    if sha is not None:
        blob = None
    return Remote(repo, rev, path, size, sha, blob)


#the files of a repo at a commit from the hub api, a branch name pins the commit it points at now
def hubFiles(repo, rev, tmpDir):
    url = f"{hubUrl}/api/models/{repo}/revision/{rev}?blobs=true"
    tmp = tempIn(tmpDir, "hf-api.json")
    try:
        download(url, tmp, apiMax, quiet=True)
        info = json.loads(tmp.read_text("utf-8"))
    except ValueError as e:
        #rule 0: the same InstallError contract
        raise InstallError(f"Hugging Face answered with something that is not JSON for {repo}.") from e
    finally:
        dropFile(tmp)
    if not isinstance(info, dict):
        #rule 0: the same InstallError contract
        raise InstallError(f"Hugging Face did not answer for {repo}.")
    commit = str(info.get("sha", ""))
    pinned = commitPattern.fullmatch(rev) is not None
    if (pinned and commit != rev) or not commitPattern.fullmatch(commit):
        #rule 0: the same InstallError contract
        raise InstallError(f"Hugging Face did not answer for {repo} at the pinned commit {rev[:12]}.")
    out = {}
    for sibling in info.get("siblings") or []:
        remote = remoteOf(repo, commit, sibling)
        if remote is not None:
            out[remote.path] = remote
    if not out:
        #rule 0: the same InstallError contract
        raise InstallError(f"Hugging Face listed no usable files for {repo} at {commit[:12]}.")
    return out


#one file to fetch, where it goes in the engine folder and its allowed size range
class Want:

    def __init__(self, remote, dest, cap):
        self.remote = remote
        self.dest = dest
        self.cap = cap


#the sha256 of the file already in place when it is the locked copy of this very remote file, else None
def haveFile(dest, want, old):
    meta = None
    if old:
        meta = old.get("files", {}).get(want.dest)
    path = dest / want.dest
    info = regular(path)
    remote = want.remote
    if not meta or info is None or info.st_size != remote.size or meta.get("size") != remote.size:
        return None
    if meta.get("repo") != remote.repo or meta.get("path") != remote.path:
        return None
    if remote.sha256 and meta.get("sha256") != remote.sha256:
        text = f"{want.dest}: the pinned upstream file's checksum differs from the one recorded at install time."
        #rule 0: the same InstallError contract
        raise InstallError(f"{text} Refusing to continue; delete the folder and install again if you trust it.")
    #a small file of another revision or changed on disk is fetched again
    if remote.sha256 is None and remote.blob and gitBlobSha1(path, info.st_size) != remote.blob:
        return None
    digest = sha256File(path)
    if digest != meta.get("sha256"):
        return None
    return digest


#the lock entry of a fetched file
def fileEntry(digest, remote):
    return {"sha256": digest, "size": remote.size, "repo": remote.repo, "rev": remote.rev, "path": remote.path}


#download one wanted file into a temporary file and check its size and hash, the temporary path is returned
def fetchOne(dest, want):
    remote = want.remote
    if remote.size > 2e6:
        print(f"  downloading {want.dest} ({remote.size / 1e6:.1f} MB)")
    else:
        print(f"  downloading {want.dest}")
    tmp = tempIn(dest, want.dest)
    return tmp


#check a downloaded file against the size and hash the hub published, its sha256 when it matches
def checkDownload(tmp, remote):
    info = regular(tmp)
    if info is None or info.st_size != remote.size:
        got = "?"
        if info is not None:
            got = info.st_size
        #rule 0: the same InstallError contract
        raise InstallError(f"{remote.path}: downloaded size {got} is not {remote.size}. Deleted.")
    digest = sha256File(tmp)
    if remote.sha256 is not None and digest != remote.sha256:
        #rule 0: the same InstallError contract
        raise InstallError(f"SHA-256 mismatch for {remote.path} (got {digest}, want {remote.sha256}). Deleted.")
    if remote.sha256 is None and gitBlobSha1(tmp, info.st_size) != remote.blob:
        #rule 0: the same InstallError contract
        raise InstallError(f"Checksum mismatch for {remote.path} (git blob hash). Deleted.")
    return digest


#download every wanted file not already in place, check all of them, then move all of them into place
def fetchAll(dest, wants, old):
    staged = []
    files = {}
    try:
        for want in wants:
            remote = want.remote
            if remote.size < want.cap[0] or remote.size > want.cap[1]:
                #rule 0: the same InstallError contract
                raise InstallError(f"{remote.path} has an unexpected size ({remote.size} bytes).")
            have = haveFile(dest, want, old)
            if have:
                print(f"  ok (already have) {want.dest}")
                files[want.dest] = fileEntry(have, remote)
                continue
            tmp = fetchOne(dest, want)
            staged.append((tmp, dest / want.dest))
            download(remote.url(), tmp, want.cap[1], quiet=remote.size < 2000000)
            files[want.dest] = fileEntry(checkDownload(tmp, remote), remote)
    except BaseException:
        for tmp, final in staged:
            dropFile(tmp)
        raise
    #os.replace replaces a link planted at the final name, it never writes through it
    for tmp, final in staged:
        os.replace(tmp, final)
    return files


#write the files made here and the lock.json that the engines check before they load
def finish(dest, engine, files, extraFiles, voices, default, package, sources, licence, extra=None):
    for rel in extraFiles:
        data = extraFiles[rel]
        writeAtomic(dest / rel, data)
        files[rel] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "made_here": True}
    sourceList = []
    for repo, revision in sources:
        sourceList.append({"repo": repo, "revision": revision})
    lock = {"format": 1, "engine": engine, "package": {"name": package[0], "version": package[1]},
            "sources": sourceList, "licence": licence, "files": files, "voices": voices,
            "default_voice": default, "installed_at": int(time.time())}
    if extra:
        lock.update(extra)
    writeAtomic(dest / lockName, json.dumps(lock, indent=1).encode())
    return lock


#the revision a lock recorded for a repo, so a reinstall keeps the commit the first install pinned
def lockedRevision(lock, repo):
    if not lock:
        return ""
    for source in lock.get("sources") or []:
        if isinstance(source, dict) and source.get("repo") == repo:
            revision = str(source.get("revision", ""))
            if commitPattern.fullmatch(revision):
                return revision
    return ""
