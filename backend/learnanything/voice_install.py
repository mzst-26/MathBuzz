#install a local voice, ./start --get-voice [phonon|pocket|kokoro|kitten|piper] runs main, phonon by default
import argparse
import ast
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

from .config import loadSettings
from .config import projectRoot
from .voice import modelMinBytes
from .voice import voiceBytes
from .voice import voiceDir
from .voice import voicePattern
from .voice import voiceStatus
from .voices.hub import InstallError as HubError
from .voices.hub import dropFile
from .voices.hub import tempIn
from .voices.hub import writeAtomic
from .voices.store import realDir
from .voices.store import regular

#kokoro v1.0 release files (Apache-2.0) and their pinned sha256
release = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
releaseFiles = {
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
}
#a copied model.onnx must be the upstream float32 file or the Study Hub float16 weights form of it
modelSha256 = {
    "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "0fd5262a7c6cee502fb7727c6f2d91f60743a1fa2effc69f4f5d476427858d5b",
}
#raw 510 by 256 float32 tables split from the pinned voices-v1.0.bin
voiceSha256 = {
    "af_heart": "d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b",
    "af_bella": "f69d836209b78eb8c66e75e3cda491e26ea838a3674257e9d4e5703cbaf55c8b",
    "af_nicole": "cd2191ab31b914ed7b318416b0e4440fdf392ddad9106a060819aa600a64f59a",
    "am_michael": "1d1f21dd8da39c30705cd4c75d039d265e9bc4a2a93ed09bc9e1b1225eb95ba1",
    "am_fenrir": "c27989f741f7ee34d273a39d8a595cc0837d35f5ced9a29b7cc162614616df43",
    "bf_emma": "669fe0647f9dd04fcab92f1439a40eeb4c8b4ab1f82e4996fe3d918ce4a63b73",
    "bf_isabella": "3754352c4aaa46d17f27654ab7518d65b62ad6163a0f55a5f4330c2da2c4e94f",
    "bm_george": "c4b235a4c1f2cd3b939fed08b899ce9385638b763f7b73a59616c4fc9bd6c9bc",
    "bm_fable": "f889083196807b4adb15e9204252165f503b8d33d3982e681c52443c49d798f1",
}
modelMaxBytes = 400000000
#english voices with the best grades in the Kokoro model card, a is US and b is UK, f and m female and male
keepVoices = ["af_heart", "af_bella", "af_nicole", "am_michael", "am_fenrir", "bf_emma", "bf_isabella", "bm_george",
              "bm_fable"]
studyHubCopy = projectRoot.parent / "site" / "models" / "kokoro"
blockSize = 1 << 20
serverEngines = ("phonon", "pocket", "kitten", "piper")


#a kokoro install step failed
class InstallError(RuntimeError):
    pass


#the sha256 of a file
def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        block = f.read(blockSize)
        while block:
            digest.update(block)
            block = f.read(blockSize)
    return digest.hexdigest()


#a plausible onnx model, a regular file of a sane size starting like a protobuf ModelProto
def looksLikeOnnx(path):
    info = regular(path)
    if info is None or info.st_size < modelMinBytes or info.st_size > modelMaxBytes:
        return False
    try:
        with path.open("rb") as f:
            return f.read(1) == b"\x08"
    except OSError:
        return False


#the known voices in a folder with the right size
def voiceFiles(folder):
    if not realDir(folder):
        return []
    out = []
    for f in folder.glob("*.bin"):
        info = regular(f)
        if voicePattern.match(f.stem) and f.stem in voiceSha256 and info is not None and info.st_size == voiceBytes:
            out.append(f.stem)
    return sorted(out)


#the voices a folder can supply when it holds a usable model, hashes are checked while copying
def validSource(src):
    if not realDir(src) or not looksLikeOnnx(src / "model.onnx"):
        return []
    return voiceFiles(src / "voices")


#copy a regular file into a new temporary file in d, hashing the bytes as they are written
def copyChecked(src, d, name, maxBytes):
    if regular(src) is None:
        #rule 0: installers stop with InstallError, the command line prints the message
        raise InstallError(f"{src} is not a regular file (links are not followed).")
    tmp = tempIn(d, name)
    digest = hashlib.sha256()
    count = 0
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        with open(tmp, "wb") as out:
            with os.fdopen(os.open(src, flags), "rb") as f:
                block = f.read(blockSize)
                while block:
                    count += len(block)
                    if count > maxBytes:
                        #rule 0: the same InstallError contract
                        raise InstallError(f"{src} is larger than expected.")
                    digest.update(block)
                    out.write(block)
                    block = f.read(blockSize)
    except BaseException:
        dropFile(tmp)
        raise
    return tmp, digest.hexdigest()


#make dest and dest/voices, refusing links
def destDirs(dest):
    for folder in (dest, dest / "voices"):
        if os.path.islink(folder):
            #rule 0: the same InstallError contract
            raise InstallError(f"{folder} is a symbolic link; refusing to write the voice through it.")
        folder.mkdir(parents=True, exist_ok=True)


#write voices/index.json from the files present
def writeIndex(dest):
    names = voiceFiles(dest / "voices")
    writeAtomic(dest / "voices" / "index.json", json.dumps(names).encode())
    return names


#stage every file of a checked copy, then move all of them into place only when every hash matched
def copyFrom(src, dest):
    voices = validSource(src)
    if not voices:
        #rule 0: the same InstallError contract
        raise InstallError(f"{src} does not hold a usable voice model (model.onnx + voices/*.bin).")
    destDirs(dest)
    staged = []
    try:
        tmp, digest = copyChecked(src / "model.onnx", dest, "model.onnx", modelMaxBytes)
        staged.append((tmp, dest / "model.onnx"))
        if digest not in modelSha256:
            #rule 0: the same InstallError contract
            raise InstallError(f"{src / 'model.onnx'} is not a known Kokoro v1.0 model (SHA-256 {digest}).")
        for voice in voices:
            tmp, digest = copyChecked(src / "voices" / f"{voice}.bin", dest / "voices", f"{voice}.bin", voiceBytes)
            staged.append((tmp, dest / "voices" / f"{voice}.bin"))
            if digest != voiceSha256[voice]:
                #rule 0: the same InstallError contract
                raise InstallError(f"voice {voice} does not match its pinned SHA-256 (got {digest}).")
    except BaseException:
        for tmp, final in staged:
            dropFile(tmp)
        raise
    for tmp, final in staged:
        os.replace(tmp, final)
    return writeIndex(dest)


#download one release file unless the right one is there, a hash mismatch deletes it
def fetch(name, dest):
    out = dest / name
    want = releaseFiles[name]
    if regular(out) is not None and sha256(out) == want:
        print(f"  ok (already have) {name}")
        return out
    if not shutil.which("curl"):
        text = "curl is needed to download the voice. Install it and run ./start --get-voice kokoro again."
        #rule 0: the same InstallError contract
        raise InstallError(text)
    part = tempIn(dest, name)
    print(f"  downloading {name}")
    cmd = ["curl", "-L", "--fail", "--retry", "3", "--progress-bar", "-o", str(part), f"{release}/{name}"]
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        dropFile(part)
        text = f"Download of {name} failed (curl exit {result.returncode}). Check your connection and retry."
        #rule 0: the same InstallError contract
        raise InstallError(text)
    got = sha256(part)
    if got != want:
        dropFile(part)
        #rule 0: the same InstallError contract
        raise InstallError(f"SHA-256 mismatch for {name} (got {got}, want {want}). The file was deleted.")
    os.replace(part, out)
    print(f"  ok {name}")
    return out


#the shape and data of an .npy array of little endian float32
def readNpy(raw):
    if raw[:6] != b"\x93NUMPY":
        #rule 0: the same InstallError contract
        raise InstallError("voices file: not an .npy array")
    if raw[6] == 1:
        size = struct.unpack("<H", raw[8:10])[0]
        start = 10
    else:
        size = struct.unpack("<I", raw[8:12])[0]
        start = 12
    header = ast.literal_eval(raw[start:start + size].decode("latin1"))
    if header["descr"] != "<f4" or header["fortran_order"]:
        #rule 0: the same InstallError contract
        raise InstallError(f"voices file: unexpected array layout {header}")
    return header["shape"], raw[start + size:]


#the voices-v1.0.bin npz of 510 by 1 by 256 tables, one raw file per voice
def splitVoices(npz, dest):
    destDirs(dest)
    folder = dest / "voices"
    with zipfile.ZipFile(npz) as z:
        for name in keepVoices:
            shape, data = readNpy(z.read(name + ".npy"))
            if tuple(shape) != (510, 1, 256) or len(data) != voiceBytes:
                #rule 0: the same InstallError contract
                raise InstallError(f"voice {name}: unexpected shape {shape}")
            if hashlib.sha256(data).hexdigest() != voiceSha256.get(name):
                #rule 0: the same InstallError contract
                raise InstallError(f"voice {name} does not match its pinned SHA-256.")
            writeAtomic(folder / f"{name}.bin", data)
    return writeIndex(dest)


#store large float32 weights as float16 with a cast back to float32 in the graph, needs onnx and numpy
def fp16Weights(src, dst, minElems=1024):
    import numpy as np
    import onnx
    from onnx import helper
    from onnx import numpy_helper

    model = onnx.load(str(src))
    graph = model.graph
    newInits = []
    casts = []
    count = 0
    for init in graph.initializer:
        arr = numpy_helper.to_array(init)
        small = arr.dtype == np.float32 and arr.size >= minElems and np.isfinite(arr).all()
        if small and np.abs(arr).max() < 6e4:
            half = numpy_helper.from_array(arr.astype(np.float16), init.name + "__fp16")
            newInits.append(half)
            cast = helper.make_node("Cast", [half.name], [init.name], to=onnx.TensorProto.FLOAT,
                                    name=init.name + "__cast")
            casts.append(cast)
            count += 1
        else:
            newInits.append(init)
    del graph.initializer[:]
    graph.initializer.extend(newInits)
    nodes = list(graph.node)
    del graph.node[:]
    graph.node.extend(casts + nodes)
    onnx.save(model, str(dst))
    return count


#true when onnx and numpy can be imported
def haveOnnx():
    try:
        import numpy
        import onnx
    except ImportError:
        return False
    return numpy is not None and onnx is not None


#shrink the downloaded float32 model to float16 weights when onnx is installed
def storeModel(full, dest):
    if not haveOnnx():
        print("  (the 'onnx' package isn't installed, so the full 325 MB model is kept; "
              "'.venv/bin/pip install onnx' then run this again to shrink it)")
        os.replace(full, dest / "model.onnx")
        return
    tmp = tempIn(dest, "model.onnx")
    try:
        count = fp16Weights(full, tmp)
        os.replace(tmp, dest / "model.onnx")
    except BaseException:
        dropFile(tmp)
        raise
    full.unlink()
    print(f"  {count} weight tensors stored as float16 (smaller file, same float32 maths)")


#download the voices and the model, both checked against their pins
def download(dest):
    destDirs(dest)
    voices = splitVoices(fetch("voices-v1.0.bin", dest), dest)
    (dest / "voices-v1.0.bin").unlink(missing_ok=True)
    if not looksLikeOnnx(dest / "model.onnx"):
        storeModel(fetch("kokoro-v1.0.onnx", dest), dest)
    return voices


#copy kokoro from a checked local folder, else download it
def install(dest, source=None, allowDownload=True):
    destDirs(dest)
    candidates = [studyHubCopy]
    if source:
        candidates = [source]
    for src in candidates:
        if not src or src.resolve() == dest.resolve() or not validSource(src):
            continue
        print(f"Copying the voice from {src} (no download)…")
        try:
            voices = copyFrom(src, dest)
        except InstallError as e:
            #the folder the student named says why it was refused
            if source:
                raise
            print(f"  not used: {e}")
            continue
        return {"how": "copied", "from": str(src), "voices": voices}
    if source:
        #rule 0: the same InstallError contract
        raise InstallError(f"{source} does not hold a usable voice model (model.onnx + voices/*.bin).")
    if not allowDownload:
        #rule 0: the same InstallError contract
        raise InstallError("No local copy found and downloading is turned off.")
    print("Downloading the voice (Kokoro-82M, about 170 MB, checked with SHA-256)…")
    return {"how": "downloaded", "voices": download(dest)}


def installKokoroCli(args, settings):
    dest = voiceDir(settings.dataDir)
    try:
        result = install(dest, args.source, allowDownload=not args.noDownload)
    except InstallError as e:
        print(f"Voice not installed: {e}", file=sys.stderr)
        return 1
    status = voiceStatus(settings.dataDir)
    if not status["installed"]:
        print(f"Voice files written, but they don't look complete: {status['detail']}", file=sys.stderr)
        return 1
    print(f"Natural voice ready in {dest} ({result['how']}; voices: {', '.join(status['voices'])}).")
    print("Choose a voice and speed under Display → Voice in the app, and press Test voice.")
    return 0


#the installer and the engine class of a server engine
def serverParts(engine):
    from .voices import install as serverInstall
    from .voices import standalone
    from .voices.service import defaultEngines
    installers = {"phonon": serverInstall.installPhonon, "pocket": serverInstall.installPocket,
                  "kitten": standalone.installKitten, "piper": standalone.installPiper}
    return installers[engine], defaultEngines


#phonon, pocket, kitten and piper, pinned packages and pinned files checked by hash
def installServerCli(engine, settings):
    from .voices.store import engineDir
    dest = engineDir(settings.dataDir, engine)
    installer, defaultEngines = serverParts(engine)
    try:
        lock = installer(dest)
    except (HubError, InstallError) as e:
        print(f"Voice not installed: {e}", file=sys.stderr)
        return 1
    engineObject = defaultEngines(settings.dataDir)[engine]
    status = engineObject.status()
    if not status.installed:
        print(f"Voice files written, but something is missing: {status.detail}", file=sys.stderr)
        return 1
    labels = []
    for voice in status.voices:
        labels.append(voice.label)
    print(f"{engineObject.label} ready in {dest} (voices: {', '.join(labels)}; licence: {lock.get('licence', '')}).")
    print("In the app: Display → Voice → check again (or restart Learn Anything), choose it and press Test voice.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="./start --get-voice", description="Install a local natural voice.")
    choices = ("phonon", "pocket", "kokoro", "kitten", "piper")
    helpText = ("phonon (default: the most natural, about 70 MB), pocket (optional: Pocket TTS, needs PyTorch), "
                "kokoro (runs in the browser, about 170 MB), kitten (small, US English, its own runtime), "
                "piper (fast, British and American voices, its own runtime)")
    parser.add_argument("engine", nargs="?", default=None, choices=choices, help=helpText)
    parser.add_argument("--from", dest="source", type=Path, help="kokoro only: copy from this folder")
    onlyCopy = "kokoro only: only copy from a local folder"
    parser.add_argument("--no-download", dest="noDownload", action="store_true", help=onlyCopy)
    args = parser.parse_args(argv)
    settings = loadSettings()
    #the old spelling ./start --get-voice --from PATH still means kokoro
    if args.engine is None:
        args.engine = "phonon"
        if args.source or args.noDownload:
            args.engine = "kokoro"
    if args.engine != "kokoro" and (args.source or args.noDownload):
        parser.error("--from and --no-download apply to kokoro only")
    if args.engine == "kokoro":
        return installKokoroCli(args, settings)
    return installServerCli(args.engine, settings)



if __name__ == "__main__":
    sys.exit(main())
