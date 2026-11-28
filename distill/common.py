#shared helpers of the distillation steps, paths, json lines, config and running commands
import json
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
backendDir = root / "backend"
benchDir = root / "bench"
#rule 0: the steps run as scripts and the backend is not installed as a package, so its folders must be importable
for folder in (here, backendDir, benchDir):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

allRoles = ["outline", "section", "explain", "tutor", "summary"]
defaultConfig = here / "config.json"


#a comma separated text as a list without empty parts
def splitList(text):
    parts = []
    for part in text.split(","):
        part = part.strip()
        if part:
            parts.append(part)
    return parts


#the roles a command line asks for, all roles when it names none
def pickRoles(text):
    if not text:
        return list(allRoles)
    roles = splitList(text)
    for role in roles:
        if role not in allRoles:
            print(f"Unknown role {role}, the roles are {', '.join(allRoles)}")
            return None
    return roles


#the config file as a dict, None when it cannot be read
def loadConfig(path):
    path = Path(path)
    if not path.exists():
        print(f"Config not found {path}")
        return None
    try:
        return json.loads(path.read_text())
    except ValueError as err:
        print(f"Config is not valid json {path}: {err}")
        return None


#the folder where the data and the work files of a run live, made when it is missing
def folderOf(config, key, make=True):
    base = Path(config["paths"][key])
    if not base.is_absolute():
        base = root / base
    if make:
        base.mkdir(parents=True, exist_ok=True)
    return base


#every row of a json lines file, an empty list when the file is missing
def readJsonl(path):
    path = Path(path)
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


#write rows as json lines, one row per line
def writeJsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for row in rows:
        lines.append(json.dumps(row, ensure_ascii=False))
    text = "\n".join(lines)
    if lines:
        text += "\n"
    path.write_text(text)


#add one row to a json lines file
def appendJsonl(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


#the command as one readable line
def commandText(args):
    parts = []
    for a in args:
        a = str(a)
        if " " in a:
            a = f'"{a}"'
        parts.append(a)
    return " ".join(parts)


#run an external command, a dry run only prints it, a recorder list collects the arguments instead of running
def runCommand(args, dryRun=False, recorder=None, cwd=None):
    args = list(args)
    if dryRun:
        print("would run: " + commandText(args))
        return 0
    if recorder is not None:
        recorder.append(args)
        return 0
    print("running: " + commandText(args))
    done = subprocess.run(args, cwd=cwd)
    return done.returncode


#the shared command line options of every step
def addCommon(parser):
    parser.add_argument("--config", default=str(defaultConfig), help="config file, default distill/config.json")
    parser.add_argument("--roles", default="", help="comma separated roles, default all")
    parser.add_argument("--dryRun", action="store_true", help="print what would happen, write and run nothing")
