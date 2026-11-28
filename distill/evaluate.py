#step five, compare the student with its base model and the teacher on the bench tasks and on held out examples
import argparse
import datetime
import json
import sys

#rule 0: importing common puts the backend and bench folders on the import path
import common
import ollamaApi
import prompts
import replyChecks
import report
import run

#the bench task role that matches a distill role, outline has no bench task
benchRoles = {"section": "section", "tutor": "tutor", "summary": "summary", "explain": "checks"}


#the three models compared for a role
def modelsFor(config, role):
    return {"student": config["export"]["namePrefix"] + role, "base": config["base"]["ollama"],
            "teacher": config["teacher"]["model"]}


#the messages a model gets for a held out example, the teacher gets the apps own prompt
def messagesFor(kind, row, meta):
    if kind == "teacher":
        return meta["teacher"]
    return row["messages"][:-1]


#the pass rate of one model on the held out examples of a role, and the mean tokens per second
def heldOutRate(role, kind, model, rows, metas, config, chat):
    schema = None
    if role in prompts.jsonRoles:
        schema = prompts.jsonSchemaOf(role)
    limits = config["filter"]["tutorWords"]
    limit = config["generate"]["maxTokens"][role]
    passed = 0
    speeds = []
    for i in range(len(rows)):
        messages = messagesFor(kind, rows[i], metas[i])
        result = chat(config["evaluate"]["url"], model, messages, schema=schema, think=False, numPredict=limit,
                      temperature=0.2)
        if result["error"]:
            continue
        problems, target = replyChecks.checkReplyFor(role, result["text"], metas[i]["meta"], limits)
        if not problems:
            passed += 1
        if result["tps"]:
            speeds.append(result["tps"])
    speed = 0.0
    if speeds:
        speed = sum(speeds) / len(speeds)
    return {"model": model, "kind": kind, "role": role, "passed": passed, "total": len(rows), "tps": speed}


#the rows of the bench json file of one role, empty when the bench wrote nothing
def benchRows(folder):
    rows = []
    for path in sorted(folder.glob("*.json")):
        rows += json.loads(path.read_text()).get("rows", [])
    return rows


#a markdown table of the held out results
def heldOutTable(results):
    lines = ["| role | model | kind | passed | tokens/s |", "|---|---|---|---|---|"]
    for r in results:
        rate = "n/a"
        if r["total"]:
            rate = f"{r['passed']}/{r['total']} ({100 * r['passed'] / r['total']:.0f}%)"
        lines.append(f"| {r['role']} | {r['model']} | {r['kind']} | {rate} | {r['tps']:.1f} |")
    return "\n".join(lines) + "\n"


#one sentence per role about the student against the base model and the teacher
def verdictLines(results):
    lines = []
    byRole = {}
    for r in results:
        byRole.setdefault(r["role"], {})[r["kind"]] = r
    for role in byRole:
        kinds = byRole[role]
        if len(kinds) < 3 or not kinds["student"]["total"]:
            lines.append(f"- {role}: not all three models were measured")
            continue
        rates = {}
        for k in kinds:
            rates[k] = kinds[k]["passed"] / kinds[k]["total"]
        lines.append(f"- {role}: student {rates['student']:.0%}, base {rates['base']:.0%}, teacher "
                     f"{rates['teacher']:.0%}. Student minus base {rates['student'] - rates['base']:+.0%}, "
                     f"teacher minus student {rates['teacher'] - rates['student']:+.0%}.")
    return lines


#the full report text
def reportText(stamp, config, results, bench):
    lines = [f"# Distillation report {stamp}", "",
             "Held out examples come from topics the student never trained on. A pass means the reply meets every "
             "deterministic check of `distill/replyChecks.py` (schema, app checks, grounding). These are checks, "
             "not human grades: read some replies before trusting a number.", "", "## Held out pass rate", "",
             heldOutTable(results), "## Student against base and teacher", ""]
    lines += verdictLines(results)
    lines += ["", "## Bench tasks", ""]
    if not bench:
        lines.append("No bench rows were written.")
    for role in bench:
        lines += [f"### {role}", "", report.markdown(bench[role]), ""]
    lines.append(f"Base model {config['base']['ollama']}, teacher {config['teacher']['model']}.")
    return "\n".join(lines) + "\n"


#command line options
def parseArgs(argv):
    parser = argparse.ArgumentParser(description="compare the student with its base model and the teacher")
    common.addCommon(parser)
    parser.add_argument("--url", default="", help="ollama url, default from the config")
    parser.add_argument("--heldOut", type=int, default=0, help="held out examples per role, default from the config")
    parser.add_argument("--skipBench", action="store_true", help="only run the held out examples")
    return parser.parse_args(argv)


#run the comparison, chat, lister and bench can be replaced in tests
def main(argv=None, chat=ollamaApi.chatStream, lister=ollamaApi.listTags, bench=run.main):
    args = parseArgs(argv)
    config = common.loadConfig(args.config)
    roles = common.pickRoles(args.roles)
    if config is None or roles is None:
        return 1
    if args.url:
        config["evaluate"]["url"] = args.url
    count = args.heldOut or config["evaluate"]["heldOut"]
    dataDir = common.folderOf(config, "data")
    stamp = datetime.date.today().isoformat()
    reports = common.folderOf(config, "reports", make=not args.dryRun) / stamp
    installed = []
    if not args.dryRun:
        installed = lister(config["evaluate"]["url"])
    results = []
    benchData = {}
    for role in roles:
        names = modelsFor(config, role)
        rows = common.readJsonl(dataDir / role / "valid.jsonl")[:count]
        metas = common.readJsonl(dataDir / role / "valid.meta.jsonl")[:count]
        print(f"{role}: {len(rows)} held out examples, models {names}")
        if args.dryRun:
            continue
        for kind in ("student", "base", "teacher"):
            if names[kind] not in installed:
                print(f"{role}: {names[kind]} is not installed, skipped")
                results.append({"model": names[kind], "kind": kind, "role": role, "passed": 0, "total": 0, "tps": 0.0})
                continue
            results.append(heldOutRate(role, kind, names[kind], rows, metas, config, chat))
        if args.skipBench or role not in benchRoles:
            continue
        out = reports / f"bench-{role}"
        models = ",".join(names.values())
        code = bench(["--models", models, "--roles", benchRoles[role], "--url", config["evaluate"]["url"],
                      "--out", str(out), "--noThink"])
        if code == 0:
            benchData[role] = benchRows(out)
    if args.dryRun:
        print("Dry run, nothing was run or written")
        return 0
    reports.mkdir(parents=True, exist_ok=True)
    text = reportText(stamp, config, results, benchData)
    (reports / "report.md").write_text(text)
    (reports / "heldout.json").write_text(json.dumps(results, indent=2))
    print(text)
    print(f"Wrote {reports / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
