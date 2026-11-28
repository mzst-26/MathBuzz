#runs whisper.cpp on one recording, converts it to 16 kHz wav first when ffmpeg is there, and writes result.json
import json
import os
import re
import subprocess
import sys


#run one command and stop with its last error line
def step(argv, timeout):
    done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if done.returncode != 0:
        lines = done.stderr.strip().splitlines() or ["failed"]
        sys.stderr.write("Error: " + lines[-1] + "\n")
        sys.exit(1)


#the lower case words of a text
def wordsOf(text):
    return re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower())


#the share of expected words that were said, in order, this is a word match and not a pronunciation score
def wordMatch(expected, said):
    wanted = wordsOf(expected)
    heard = wordsOf(said)
    if not wanted:
        return None
    position = 0
    hits = []
    missed = []
    for word in wanted:
        if word in heard[position:]:
            position = heard.index(word, position) + 1
            hits.append(word)
        else:
            missed.append(word)
    return {"expectedWords": len(wanted), "matched": len(hits), "ratio": round(len(hits) / len(wanted), 2),
            "missed": missed}


#the arguments are the work folder, the whisper command, the model, the language, the recording and ffmpeg or empty
def main(argv):
    workDir, whisper, model, language, audio, ffmpeg = argv[1:7]
    out = os.path.join(workDir, "out")
    wav = audio
    if ffmpeg:
        wav = os.path.join(workDir, "clip16k.wav")
        step([ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-protocol_whitelist", "file", "-i", audio, "-vn",
              "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav], 120)
    base = os.path.join(out, "transcript")
    step([whisper, "-m", model, "-f", wav, "-l", language, "-oj", "-of", base, "-np"], 120)
    with open(base + ".json", encoding="utf-8") as f:
        raw = json.load(f)
    segments = []
    parts = []
    for item in raw.get("transcription", []):
        text = item.get("text", "").strip()
        if not text:
            continue
        offsets = item.get("offsets", {})
        segments.append({"start": round(offsets.get("from", 0) / 1000, 2), "end": round(offsets.get("to", 0) / 1000, 2),
                         "text": text})
        parts.append(text)
    said = " ".join(parts)
    with open(os.path.join(workDir, "params.json"), encoding="utf-8") as f:
        params = json.load(f)
    result = {"text": said, "segments": segments, "language": raw.get("result", {}).get("language", language)}
    if params.get("expectedText"):
        result["wordMatch"] = wordMatch(params["expectedText"], said)
        result["note"] = "Word match compares words only. It is not a pronunciation score."
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    os.remove(base + ".json")


main(sys.argv)
