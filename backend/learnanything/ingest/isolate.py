#reads a file in a child process so a parser bomb or crash cannot take the app down
import logging
import multiprocessing
import queue
import re
import time

from .extract import extract
from .units import UnsupportedFile

log = logging.getLogger("learnanything.ingest")
loopPattern = re.compile(r"(.{12,}?)\1{4,}", re.S)
#the child may use this much memory, it is only enforced on linux
memoryLimit = 6 * 1024 ** 3
maxVisionText = 12000


#best effort guard against parser bombs
def limitResources():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (memoryLimit, memoryLimit))
    except (ImportError, ValueError, OSError):
        pass


#runs in a fresh interpreter, the answer goes back through the queue as (status, payload)
def child(results, args):
    limitResources()
    try:
        results.put(("ok", extract(*args)))
    except UnsupportedFile as error:
        results.put(("unsupported", str(error)))
    except MemoryError:
        results.put(("unsupported", "This file needs too much memory to read safely."))
    except Exception as error:
        #any parser failure is reported to the parent
        results.put(("error", f"{type(error).__name__}: {error}"))


#wait for the answer of the child, a dead or slow child is an error for the student
def waitForChild(results, process, timeout):
    deadline = time.monotonic() + timeout
    while True:
        try:
            return results.get(timeout=1.0)
        except queue.Empty:
            if not process.is_alive():
                raise UnsupportedFile("The file reader stopped unexpectedly (the file may be damaged or too large).")
            if time.monotonic() > deadline:
                process.kill()
                raise UnsupportedFile(f"Reading this file took longer than {int(timeout)} s and was stopped.")


#extract a file in a child process, args are the arguments of extract
def runIsolated(args, timeout):
    context = multiprocessing.get_context("spawn")
    results = context.Queue()
    process = context.Process(target=child, args=(results, args), daemon=True)
    process.start()
    try:
        status, payload = waitForChild(results, process, timeout)
    finally:
        process.join(5)
        if process.is_alive():
            process.kill()
    if status == "ok":
        return payload
    if status == "unsupported":
        raise UnsupportedFile(payload)
    log.warning("extraction failed: %s", payload)
    raise UnsupportedFile("This file couldn't be read. It may be damaged, password-protected or an unusual variant "
                          "of the format.")


#vision models sometimes loop, long repeats are collapsed and the length is capped
def guardVisionText(text):
    text = loopPattern.sub(r"\1", text)
    out = []
    last = None
    repeats = 0
    for line in text.splitlines():
        if line == last and line.strip():
            repeats += 1
        else:
            repeats = 0
        last = line
        if repeats < 3:
            out.append(line)
    return "\n".join(out)[:maxVisionText].strip()
