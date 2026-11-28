#smallmode on tiny models against the normal section draft on larger ones, run with the backend venv python
#../.venv/bin/python bench/smallrun.py --tiny qwen3.5:0.8b,qwen3:0.6b --normal qwen2.5:14b --fallback qwen2.5:7b
import argparse
import datetime
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
#rule 0: run as a script, the folder of this file must be importable for its own modules
if str(here) not in sys.path:
    sys.path.insert(0, str(here))

import ollamaApi
import sectionBench


#the mean of a list, None when it is empty
def mean(values):
    if not values:
        return None
    total = 0.0
    for v in values:
        total += v
    return total / len(values)


#the text of a number or a dash
def fmt(value, digits=2):
    if value is None:
        return "-"
    return f"{value:.{digits}f}"


#the mean of one field of some rows, None when there are no rows
def column(rows, field):
    values = []
    for r in rows:
        values.append(r[field])
    return mean(values)


#the largest value of one field of some rows
def top(rows, field):
    best = 0.0
    for r in rows:
        best = max(best, r[field])
    return best


#rows averaged per mode and model
def aggregate(rows):
    groups = {}
    order = []
    for r in rows:
        key = (r["mode"], r["model"], r["fallback"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(r)
    out = []
    for key in order:
        group = groups[key]
        ok = []
        for r in group:
            if not r["error"]:
                ok.append(r)
        out.append({"mode": key[0], "model": key[1], "fallback": key[2], "runs": len(group),
                    "errors": len(group) - len(ok), "quality": column(ok, "quality"),
                    "seconds": column(ok, "seconds"), "calls": column(ok, "modelCalls"),
                    "fallbackCalls": column(ok, "fallbackCalls"), "memoryGb": top(group, "memoryGb")})
    return out


#a markdown table, the last column says how a small row compares with the best normal row
def markdown(table):
    best = None
    for r in table:
        if r["mode"] == "normal" and r["quality"] is not None:
            if best is None or r["quality"] > best:
                best = r["quality"]
    lines = ["| mode | model | fallback | quality | seconds per section | model calls | fallback calls | memory GB | "
             "errors | vs best normal |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in table:
        gap = "-"
        if r["quality"] is not None and best is not None and r["mode"] == "small":
            gap = f"{r['quality'] - best:+.2f}"
        lines.append(f"| {r['mode']} | {r['model']} | {r['fallback'] or '-'} | {fmt(r['quality'])} | "
                     f"{fmt(r['seconds'], 1)} | {fmt(r['calls'], 1)} | {fmt(r['fallbackCalls'], 1)} | "
                     f"{fmt(r['memoryGb'], 1)} | {r['errors']}/{r['runs']} | {gap} |")
    return "\n".join(lines) + "\n"


def splitList(text):
    parts = []
    for part in (text or "").split(","):
        part = part.strip()
        if part:
            parts.append(part)
    return parts


def parseArgs(argv):
    parser = argparse.ArgumentParser(description="smallmode on tiny models against the normal section draft")
    parser.add_argument("--tiny", default="", help="comma separated tiny ollama tags, written with smallmode")
    parser.add_argument("--normal", default="", help="comma separated larger tags, written with the normal mode")
    parser.add_argument("--fallback", default="", help="a larger tag that takes over parts smallmode cannot pass")
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--tasks", default="", help="comma separated task ids, default all")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--out", default=str(here / "results"))
    return parser.parse_args(argv)


#keeps the models that are installed and prints the pull command of the others
def installedOnly(url, tags):
    have = ollamaApi.listTags(url)
    kept = []
    for tag in tags:
        if tag in have or tag + ":latest" in have:
            kept.append(tag)
        else:
            print(f"Skipping {tag}, not installed. Run: ollama pull {tag}")
    return kept


def main(argv=None):
    args = parseArgs(argv)
    if not ollamaApi.listTags(args.url):
        print(f"No models listed at {args.url}, is ollama running")
        return 1
    tiny = installedOnly(args.url, splitList(args.tiny))
    normal = installedOnly(args.url, splitList(args.normal))
    fallback = args.fallback
    if fallback and not installedOnly(args.url, [fallback]):
        fallback = ""
    tasks = sectionBench.loadSectionTasks(None, splitList(args.tasks))
    if not tasks or not (tiny or normal):
        print("Nothing to run: no tasks or no installed models")
        return 1
    rows = sectionBench.runAll(args.url, tiny, normal, fallback, tasks, args.repeats)
    for r in rows:
        print(f"{r['mode']} {r['model']} {r['task']} quality {r['quality']:.2f} {r['seconds']:.1f}s {r['error']}")
    table = aggregate(rows)
    stamp = "small-" + datetime.date.today().isoformat()
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stamp}.json").write_text(json.dumps({"rows": table, "runs": rows}, indent=2))
    (folder / f"{stamp}.md").write_text(markdown(table))
    print(markdown(table))
    return 0


if __name__ == "__main__":
    sys.exit(main())
