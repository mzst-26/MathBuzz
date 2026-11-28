#turn benchmark runs into averages per model and role, a json file and a markdown table
import json
from pathlib import Path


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


#average the runs of each model and role, runs are dicts with model, role, quality, ttft, tps, memory, error
def aggregate(runs):
    groups = {}
    order = []
    for run in runs:
        key = (run["model"], run["role"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(run)
    rows = []
    for key in order:
        group = groups[key]
        quality = []
        judge = []
        ttft = []
        tps = []
        memory = 0
        errors = 0
        for run in group:
            if run["error"]:
                errors += 1
                continue
            quality.append(run["quality"])
            if run.get("judge") is not None:
                judge.append(run["judge"])
            if run["ttft"] is not None:
                ttft.append(run["ttft"])
            if run["tps"]:
                tps.append(run["tps"])
            memory = max(memory, run.get("memory", 0))
        rows.append({"model": key[0], "role": key[1], "runs": len(group), "errors": errors,
                     "quality": mean(quality), "judge": mean(judge), "ttft": mean(ttft), "tps": mean(tps),
                     "memoryGb": memory / 1024 ** 3})
    return rows


#a markdown table of the aggregated rows
def markdown(rows):
    lines = ["| model | role | quality | judge | first token s | tokens/s | memory GB | errors |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['model']} | {row['role']} | {fmt(row['quality'])} | {fmt(row['judge'], 1)} | "
                     f"{fmt(row['ttft'])} | {fmt(row['tps'], 1)} | {fmt(row['memoryGb'], 1)} | "
                     f"{row['errors']}/{row['runs']} |")
    return "\n".join(lines) + "\n"


#write the json results and the table, returns the two paths
def writeResults(outDir, stamp, meta, runs):
    folder = Path(outDir)
    folder.mkdir(parents=True, exist_ok=True)
    rows = aggregate(runs)
    data = {"meta": meta, "rows": rows, "runs": runs}
    jsonPath = folder / f"{stamp}.json"
    jsonPath.write_text(json.dumps(data, indent=2))
    mdPath = folder / f"{stamp}.md"
    mdPath.write_text(markdown(rows))
    return jsonPath, mdPath
