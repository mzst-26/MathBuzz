#python -m learnanything.install --starter [--yes] [--list] installs the starter set before the first start
import argparse
import sys
import time

from ..config import loadSettings
from ..tools.mathset import installSet
from .recipes import planFor
from .service import buildManager
from .starter import loadStarter
from .starter import preloadId
from .starter import setupDone
from .starter import sizeText
from .starter import starterIds
from .starter import starterRows
from .starter import writeMarker

stateMarks = {"installed": "installed", "skipped": "already installed", "needsAdmin": "needs administrator rights",
              "manual": "install by hand", "failed": "failed", "blocked": "not started", "cancelled": "stopped"}


#the arguments of the command
def readArgs(argv):
    parser = argparse.ArgumentParser(prog="python -m learnanything.install")
    parser.add_argument("--starter", action="store_true", help="install the starter set")
    parser.add_argument("--tools", choices=["maths"], help="install the tools of this set, skipping installed ones")
    parser.add_argument("--list", action="store_true", help="show what the starter set would install and exit")
    parser.add_argument("--yes", action="store_true", help="do not ask before installing")
    parser.add_argument("--no-preload", action="store_true", help="do not load the small model into memory")
    parser.add_argument("--force", action="store_true", help="run even when the first run setup was done before")
    return parser.parse_args(argv)


#print the machine and the rows with their sizes, returns the total
def showPlan(manager, rows, total):
    env = manager.env
    print(f"This computer: {env.os}, {env.memoryGb} GB memory, package managers: {', '.join(env.managers) or 'none'}")
    print("Learn Anything will install:")
    for row in rows:
        print(f"  {row['name']:<28} {row['kind']:<8} {sizeText(row['sizeMb']):>8}")
    print(f"  {'Total (at most)':<37} {sizeText(total):>8}")
    print("Already installed parts are skipped. Everything stays local.")


#true when the learner agrees, a run with no keyboard installs nothing unless --yes was given
def confirm(args):
    if args.yes:
        return True
    if not sys.stdin.isatty():
        return None
    answer = input("Install now? [Y/n] ").strip().lower()
    return answer in ("", "y", "yes")


#print progress lines of a job until it ends
def follow(manager, jobId, quiet=False):
    shown = {}
    while True:
        job = manager.get(jobId)
        for item in job["items"]:
            key = (item["state"], int(item["percent"] // 10))
            if not quiet and shown.get(item["id"]) != key and item["state"] != "pending":
                shown[item["id"]] = key
                print(f"  {item['name']}: {stateMarks.get(item['state'], item['state'])} {item['percent']:.0f}%")
        if job["state"] in ("done", "failed", "cancelled"):
            return job
        time.sleep(1.0)


#the lines for what needs the attention of the learner after the run
def report(manager, job):
    for item in job["items"]:
        if item["state"] == "needsAdmin":
            print(f"{item['name']} needs administrator rights. Run this, then press Check again in the app:")
            print(f"  {item['command']}")
        elif item["state"] in ("failed", "manual", "blocked"):
            print(f"{item['name']}: {item['message']}")


#the first run setup
def runStarter(args, manager):
    starter = loadStarter()
    ids = starterIds(starter, manager.env)
    rows, total = starterRows(ids, manager, manager.components)
    showPlan(manager, rows, total)
    if args.list:
        return 0
    agreed = confirm(args)
    if agreed is None:
        #no keyboard to ask, nothing is installed and the next start in a terminal asks again
        print("Not installed: no terminal to ask. Run ./start in a terminal, or pass --yes (./start --pull).")
        return 0
    if not agreed:
        writeMarker(manager.env.dataDir, manager.env.os, [], [], declined=True)
        print("Skipped. Install parts later from the Installs page in the app.")
        return 0
    job = manager.start(ids)
    try:
        job = follow(manager, job["id"])
    except KeyboardInterrupt:
        #Ctrl+C stops the running program too, it runs in its own session and would not get the signal
        print("Stopping...")
        manager.cancel(job["id"])
        manager.wait(job["id"], 30)
        print("Stopped. Run ./start again to continue.")
        return 130
    report(manager, job)
    installed = []
    failed = []
    for item in job["items"]:
        if item["state"] in ("installed", "skipped"):
            installed.append(item["id"])
        else:
            failed.append(item["id"])
    if job["state"] != "cancelled":
        writeMarker(manager.env.dataDir, manager.env.os, installed, failed)
    if not args.no_preload and preloadId(starter, manager.env) in installed:
        print("Loading the small model into memory...")
        manager.steps.ollama.warm(preloadId(starter, manager.env).split(":", 1)[1])
    #an Ollama this run started is stopped, ./start starts it again with its own settings
    proc = manager.steps.ollamaProc
    if proc is not None:
        proc.terminate()
    return 0


#one line per tool, a failed tool prints the command to run by hand and never fails the run
def runTools(args, manager):
    ids = []
    for toolId in installSet(manager.env.memoryGb):
        #tools that run in the browser need no install and are not in the catalogue
        if "tool:" + toolId in manager.components:
            ids.append("tool:" + toolId)
    if args.list:
        for cid in ids:
            print(f"  {manager.components[cid]['name']}")
        return 0
    manager.allowAdmin = True
    job = manager.start(ids)
    try:
        job = follow(manager, job["id"], quiet=True)
    except KeyboardInterrupt:
        manager.cancel(job["id"])
        manager.wait(job["id"], 30)
        return 0
    for item in job["items"]:
        mark = stateMarks.get(item["state"], item["state"])
        print(f"  {item['name']}: {mark}")
        if item["state"] == "needsAdmin":
            print(f"    run by hand: {item['command']}")
        elif item["state"] in ("failed", "manual", "blocked"):
            plan = planFor(manager.components[item["id"]], manager.env)
            print(f"    {item['message']}")
            if plan["command"]:
                print(f"    run by hand: {plan['command']}")
    return 0


def main(argv=None):
    args = readArgs(argv)
    if args.tools:
        try:
            settings = loadSettings()
            return runTools(args, buildManager(settings.dataDir, settings.ollamaUrl))
        except Exception as error:
            #the app start must go on whatever happens here
            print(f"  Tools: could not be installed automatically ({error})")
            return 0
    if not args.starter and not args.list:
        print("Use --starter to install the starter set, or --list to see it.")
        return 2
    settings = loadSettings()
    manager = buildManager(settings.dataDir, settings.ollamaUrl)
    if setupDone(settings.dataDir) and not args.force and not args.list:
        print("First run setup was done already. Use --force to run it again.")
        return 0
    return runStarter(args, manager)


if __name__ == "__main__":
    sys.exit(main())
