#diagnose the exercise sandbox on this computer, .venv/bin/python -m learnanything.sandbox_check, it changes nothing
import os
import subprocess
import sys
import tempfile

from .orchestrator.sandbox import Sandbox
from .orchestrator.sandbox import macosProfile


#indent the lines after the first one so a long output stays readable
def indented(text):
    return text.replace("\n", "\n          ")


#run a command and print its exit code and output
def run(argv, cwd, stdin=b""):
    try:
        result = subprocess.run(argv, cwd=cwd, input=stdin, capture_output=True, timeout=20,
                                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    except Exception as e:
        print("  could not run:", e)
        return
    print(f"  exit code: {result.returncode}")
    out = result.stdout.decode("utf-8", "replace")[:600] or "(empty)"
    err = result.stderr.decode("utf-8", "replace")[:1500] or "(empty)"
    print("  stdout:", indented(out))
    print("  stderr:", indented(err))


#the recent sandbox denials for python from the macos log
def showDenials():
    cmd = ["/usr/bin/log", "show", "--last", "2m", "--style", "compact", "--predicate",
           'sender == "Sandbox" OR eventMessage CONTAINS "deny("']
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=60)
    except Exception as e:
        print("  could not read the log:", e)
        return
    lines = []
    for line in result.stdout.decode("utf-8", "replace").splitlines():
        if "deny" in line:
            lines.append(line)
    python = []
    for line in lines:
        if "ython" in line:
            python.append(line)
    if not python:
        python = lines
    if not python:
        print("  (none found; the log may need a moment, run this again)")
        return
    print("  " + "\n  ".join(python[-40:]))


def main():
    sandbox = Sandbox(tempfile.gettempdir())
    print("platform:", sys.platform, "| mode:", sandbox.mode, "|", sandbox.reason or "ok")
    print("python (base):", sandbox.python)
    print("sys.executable:", sys.executable)
    print("read roots:", *sandbox.readRoots, sep="\n  ")
    work = os.path.realpath(tempfile.mkdtemp(prefix="la-check-"))
    print("work folder:", work)
    if sandbox.mode != "macos":
        print("Not macOS: nothing more to check here.")
        return
    profile = macosProfile(work, sandbox.python, sandbox.readRoots)
    print("\n1) Python outside the sandbox, isolated (-I -S):")
    run([sandbox.python, "-I", "-S", "-c", "print('hello')"], work)
    print("\n2) Python inside the sandbox:")
    run(["/usr/bin/sandbox-exec", "-p", profile, sandbox.python, "-I", "-S", "-c", "print('hello')"], work)
    print("\n3) Python inside the sandbox, importing what the checker uses:")
    imports = "import json, ast, types, io, os, sys, math, random; print('imports ok')"
    run(["/usr/bin/sandbox-exec", "-p", profile, sandbox.python, "-I", "-S", "-c", imports], work)
    print("\n4) Recent sandbox denials (last 2 minutes):")
    showDenials()
    print("\nProfile used:\n" + profile)


if __name__ == "__main__":
    main()
