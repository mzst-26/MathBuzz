#ffmpeg run file, inputs are files from earlier jobs or uploads copied into the work folder, only file protocols
import os

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import installRoots
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import stageRef

videoKinds = (".mp4", ".webm", ".mov", ".mkv", ".gif")
audioKinds = (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".mp4", ".webm")
mediaKinds = videoKinds + audioKinds
#flags every call starts with, no network or playlists, no questions asked
base = ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file"]
#the most seconds of a start or length
maxSeconds = 3600


#problems the schema cannot see, every file must exist and have the right kind
def check(call, params):
    found = []
    template = call["template"]
    if template == "framesToMp4":
        names = []
        for ref in params["frames"]:
            found.extend(refProblems(ref, call, "a frame", (".png", ".jpg", ".jpeg")))
            names.append(os.path.splitext(str(ref.get("name", ref.get("upload", ""))))[1].lower())
        if len(set(names)) > 1:
            found.append("all frames must have the same file kind")
        if params.get("audio"):
            found.extend(refProblems(params["audio"], call, "the audio", audioKinds))
        return found
    found.extend(refProblems(params["input"], call, "the input", mediaKinds))
    return found


#copy the frames in order as f_0001.png and so on, returns the pattern or an empty text
def stageFrames(frames, dataDir, workDir):
    folder = os.path.join(workDir, "frames")
    suffix = ""
    for i in range(len(frames)):
        staged = stageRef(frames[i], dataDir, folder, f"f_{i + 1:04d}")
        if not staged:
            return ""
        suffix = os.path.splitext(staged)[1]
    return os.path.join(folder, "f_%04d" + suffix)


#the encoder settings that work in every player
mp4Flags = ["-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]


#the command of a template
def buildCommand(call, params, workDir):
    dataDir = dataDirOf(call)
    out = os.path.join(workDir, "out")
    template = call["template"]
    if template == "framesToMp4":
        pattern = stageFrames(params["frames"], dataDir, workDir)
        if not pattern:
            return None
        argv = base + ["-framerate", str(params["fps"]), "-i", pattern]
        if params.get("audio"):
            audio = stageRef(params["audio"], dataDir, workDir, "audio")
            argv += ["-i", audio, "-c:a", "aac", "-b:a", "128k", "-shortest"]
        return argv + mp4Flags + [os.path.join(out, "video.mp4")]
    source = stageRef(params["input"], dataDir, workDir, "input")
    if not source:
        return None
    if template == "trimClip":
        suffix = os.path.splitext(source)[1]
        return base + ["-ss", str(params["start"]), "-t", str(params["seconds"]), "-i", source,
                       os.path.join(out, "clip" + suffix)]
    if template == "toWav16k":
        target = os.path.join(out, "audio.wav")
        return base + ["-i", source, "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", target]
    if template == "gifPreview":
        filters = f"fps={params['fps']},scale={params['width']}:-1:flags=lanczos,"
        filters += "split[a][b];[a]palettegen[p];[b][p]paletteuse"
        return base + ["-i", source, "-vf", filters, "-loop", "0", os.path.join(out, "preview.gif")]
    return base + ["-i", source, "-ss", str(params["at"]), "-frames:v", "1", os.path.join(out, "poster.png")]


#the folders ffmpeg reads
def readRoots(call):
    return installRoots(call.get("commands", {}).get("ffmpeg"))


#the one file ffmpeg made
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in sorted(os.listdir(out)):
        path = os.path.join(out, name)
        if os.path.getsize(path) > 0:
            files.append(path)
    if not files:
        return {"files": [], "result": None, "error": "FFmpeg made no file."}
    return {"files": files, "result": None}
