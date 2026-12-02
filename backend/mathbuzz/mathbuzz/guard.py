#resource guards: stop the local AI from overloading a weak laptop; MathBuzz then uses its built-in hints
import os

import psutil

minFreeGb = 1.5
maxLoadPerCpu = 1.5
lowMemoryGb = 24


#(ok, reason): False when memory is low, the machine is busy, or MATHBUZZ_AI=off
def canRunModel():
    if os.environ.get("MATHBUZZ_AI", "").strip().lower() == "off":
        return False, "AI turned off (MATHBUZZ_AI=off)"
    freeGb = psutil.virtual_memory().available / 2**30
    if freeGb < minFreeGb:
        return False, "low memory"
    cpus = os.cpu_count() or 1
    if hasattr(os, "getloadavg") and os.name != "nt":
        load1 = os.getloadavg()[0]
        if load1 > maxLoadPerCpu * cpus:
            return False, "high load"
    return True, "ok"


#the one context size every Ollama call uses (from config), cached so modelOptions stays cheap
sharedCtxValue = None


#read num_ctx from the settings once, 8192 if the settings cannot be loaded
def sharedCtx():
    global sharedCtxValue
    if sharedCtxValue is None:
        try:
            from ..config import loadSettings
            sharedCtxValue = loadSettings().numCtx
        except Exception:
            sharedCtxValue = 8192
    return sharedCtxValue


#Ollama options that keep the model light. With a GPU: every layer on it and one CPU core spared for the OS;
#without: half the cores. 999 means "all layers" (Ollama clamps it to the layer count of the model)
def modelOptions():
    from . import hardware
    hw = hardware.detect()
    if hw["gpu"] != "none":
        return {"num_gpu": 999, "num_thread": max(1, hw["cpuCores"] - 1), "num_ctx": sharedCtx()}
    return {"num_thread": max(1, (os.cpu_count() or 1) // 2), "num_ctx": sharedCtx()}


#true below 24 GB of memory, MATHBUZZ_LOW_MEMORY=1 or 0 forces it
def lowMemory():
    forced = os.environ.get("MATHBUZZ_LOW_MEMORY", "").strip().lower()
    if forced in ("1", "true", "on"):
        return True
    if forced in ("0", "false", "off"):
        return False
    totalGb = psutil.virtual_memory().total / 2**30
    return totalGb < lowMemoryGb
