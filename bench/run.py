#benchmark local ollama models per role, python3 bench/run.py --models a,b --roles tutor,section
import argparse
import datetime
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
#rule 0: run as a script, the folder of this file must be importable for its own modules
if str(here) not in sys.path:
    sys.path.insert(0, str(here))

import checks
import ollamaApi
import report

judgeSystem = "You grade an answer for a student. Reply with JSON only: {\"score\": 1 to 5, \"reason\": \"short\"}."


#every task file of a folder, optionally only some roles
def loadTasks(folder, roles):
    tasks = []
    for path in sorted(Path(folder).glob("*.json")):
        task = json.loads(path.read_text())
        if roles and task["role"] not in roles:
            continue
        tasks.append(task)
    return tasks


#ask a larger model to grade one answer from 1 to 5, None when it fails
def judgeAnswer(url, judgeModel, task, text):
    prompt = f"Task given to the model:\n{task['prompt']}\n\nAnswer to grade:\n{checks.cleanText(text)}"
    messages = [{"role": "system", "content": judgeSystem}, {"role": "user", "content": prompt}]
    result = ollamaApi.chatStream(url, judgeModel, messages, think=False, numPredict=200, temperature=0)
    data = checks.findJson(result["text"])
    if not data or "score" not in data:
        return None
    try:
        return float(data["score"])
    except (TypeError, ValueError):
        return None


#one model on one task, returns the run dict
def runOne(args, model, task):
    messages = []
    if task.get("system"):
        messages.append({"role": "system", "content": task["system"]})
    messages.append({"role": "user", "content": task["prompt"]})
    schema = None
    if task.get("schema") and not args.noFormat:
        schema = task["schema"]
    think = None
    if args.think:
        think = True
    elif args.think is not None:
        think = False
    result = ollamaApi.chatStream(args.url, model, messages, schema, think, args.numPredict)
    run = {"model": model, "role": task["role"], "task": task["id"], "error": result["error"], "quality": 0.0,
           "judge": None, "ttft": result["ttft"], "tps": result["tps"], "total": result["total"],
           "tokens": result["evalCount"], "memory": 0, "checks": []}
    if result["error"]:
        return run
    results = checks.runChecks(task, result["text"])
    run["checks"] = results
    run["quality"] = checks.score(results)
    run["memory"] = ollamaApi.loadedSize(args.url, model)
    if args.judge:
        run["judge"] = judgeAnswer(args.url, args.judge, task, result["text"])
    return run


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="benchmark local ollama models per role")
    parser.add_argument("--models", required=True, help="comma separated ollama tags")
    parser.add_argument("--roles", default="", help="comma separated roles, default all with tasks")
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--judge", default="", help="optional larger model that grades each answer")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--tasks", default=str(here / "tasks"))
    parser.add_argument("--out", default=str(here / "results"))
    parser.add_argument("--numPredict", type=int, default=700)
    parser.add_argument("--noFormat", action="store_true", help="do not pass the json schema as constrained format")
    parser.add_argument("--think", action="store_true", default=None, help="let thinking models think")
    parser.add_argument("--noThink", dest="think", action="store_false")
    return parser.parse_args(argv)


def splitList(text):
    parts = []
    for part in text.split(","):
        part = part.strip()
        if part:
            parts.append(part)
    return parts


def main(argv=None):
    args = parseArgs(argv)
    models = splitList(args.models)
    roles = splitList(args.roles)
    tasks = loadTasks(args.tasks, roles)
    if not tasks:
        print("No tasks match the roles")
        return 1
    installed = ollamaApi.listTags(args.url)
    if not installed:
        print(f"No models listed at {args.url}, is ollama running")
        return 1
    runs = []
    for model in models:
        if model not in installed:
            print(f"Skipping {model}, not installed. Run: ollama pull {model}")
            continue
        for task in tasks:
            for i in range(args.repeats):
                run = runOne(args, model, task)
                runs.append(run)
                print(f"{model} {task['id']} quality {run['quality']:.2f} error {run['error']}")
    stamp = datetime.date.today().isoformat()
    meta = {"date": stamp, "url": args.url, "judge": args.judge, "repeats": args.repeats, "models": models}
    jsonPath, mdPath = report.writeResults(args.out, stamp, meta, runs)
    print(f"Wrote {jsonPath} and {mdPath}")
    print(report.markdown(report.aggregate(runs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
