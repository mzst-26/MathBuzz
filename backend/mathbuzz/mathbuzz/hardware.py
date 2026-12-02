#what this computer can run AI on: GPU kind and name, memory, cores; detected once and cached, never raises
import platform
import re
import shutil
import subprocess

import httpx
import psutil

ollamaBase = "http://127.0.0.1:11434"
_cache = None


#stdout of a command, or "" when it is missing, slow or fails
def run(cmd, timeout=3):
    if not shutil.which(cmd[0]):
        return ""
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return done.stdout if done.returncode == 0 else ""
    except Exception:
        return ""


#(name, gb) from `nvidia-smi --query-gpu=name,memory.total --format=csv,noheader`, e.g. "RTX 4090, 24564 MiB"
def parseNvidia(out):
    line = next((l for l in out.splitlines() if l.strip()), "")
    if not line:
        return None
    name, _, mem = line.rpartition(",")
    found = re.search(r"([\d.]+)", mem)
    if not name or not found:
        return None
    return name.strip(), round(float(found.group(1)) / 1024, 1)


#GPU name from rocminfo / rocm-smi output
def parseAmd(out):
    for pattern in (r"Marketing Name:\s*(.+)", r"Card Series:\s*(.+)", r"Card series:\s*(.+)"):
        for name in re.findall(pattern, out):
            if name.strip() and not re.search("CPU|PROCESSOR|RYZEN|EPYC", name.upper()):
                return name.strip()
    return "AMD GPU" if re.search(r"gfx\d+", out) or "GPU" in out else None


#GPU name from `vulkaninfo --summary`, skipping software renderers
def parseVulkan(out):
    for name in re.findall(r"deviceName\s*=\s*(.+)", out):
        if not re.search(r"llvmpipe|swiftshader|software", name, re.I):
            return name.strip()
    return None


def detectGpu(ramGb):
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        name = run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip() or "Apple Silicon"
        return "metal", name, ramGb   # unified memory
    found = parseNvidia(run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]))
    if found:
        return "cuda", found[0], found[1]
    out = run(["rocm-smi", "--showproductname"]) or run(["rocminfo"])
    name = parseAmd(out) if out else None
    if name:
        return "rocm", name, 0
    name = parseVulkan(run(["vulkaninfo", "--summary"], timeout=5))
    if name:
        return "vulkan", name, 0
    return "none", "", 0


#hardware summary, cached after the first call
def detect(refresh=False):
    global _cache
    if _cache is not None and not refresh:
        return _cache
    try:
        ramGb = round(psutil.virtual_memory().total / 2**30, 1)
        gpu, name, vram = detectGpu(ramGb)
        _cache = {"gpu": gpu, "gpuName": name, "vramGb": vram,
                  "cpuCores": psutil.cpu_count(logical=False) or psutil.cpu_count() or 1,
                  "cpuThreads": psutil.cpu_count() or 1, "ramGb": ramGb}
    except Exception:
        _cache = {"gpu": "none", "gpuName": "", "vramGb": 0, "cpuCores": 1, "cpuThreads": 1, "ramGb": 0}
    return _cache


#Ollama's own view of loaded models: share of each on the GPU; [] when Ollama is not running
def ollamaPs():
    try:
        models = httpx.get(f"{ollamaBase}/api/ps", timeout=1.5).json().get("models", [])
    except Exception:
        return []
    out = []
    for m in models:
        size, vram = m.get("size") or 0, m.get("size_vram") or 0
        out.append({"name": m.get("name", ""), "sizeMb": round(size / 2**20), "vramMb": round(vram / 2**20),
                    "gpuPercent": round(100 * vram / size) if size else 0})
    return out


def report():
    return {**detect(), "ollama": ollamaPs()}


#h264 hardware encoder ffmpeg offers (Manim itself renders on the CPU), or ""
def videoEncoder():
    out = run(["ffmpeg", "-hide_banner", "-encoders"], timeout=5)
    for enc in ("h264_videotoolbox", "h264_nvenc"):
        if enc in out:
            return enc
    return ""
