#per subject tiny models: build data from the raw role data, then reuse train.py, export.py and heldOutRate
import json, sys
from pathlib import Path
import common
subjects = ["linear-algebra", "calculus", "statistics", "algebra", "trigonometry", "geometry"]
common.allRoles.extend(subjects)
import filter as flt
import export
import train
import evaluate
import ollamaApi
#the model must start its reply after the empty think block, as it was trained
export.templates["chatml"] = export.chatmlTemplate.replace("<|im_start|>assistant\n{{ end }}", "<|im_start|>assistant\n<think>\n\n</think>\n\n{{ end }}")
cfgPath = str(common.here / "mathbuzz.subjects.config.json")
rawDir = common.root / "distill/mathbuzz-data/raw"
subjectOf = {int(k): v for k, v in json.loads((common.here / "maths_subject_of_topic.json").read_text()).items()}


def build(config, subject):
    kept = []
    rejected = 0
    for role in ("tutor", "summary"):
        own = common.root / "distill/mathbuzz-subj-raw" / subject / "raw"
        if own.exists():
            #a subject with its own raw folder (generated from maths_topics/<subject>.txt, topic numbers start at 0)
            rows = common.readJsonl(own / f"{role}.jsonl")
        else:
            rows = [r for r in common.readJsonl(rawDir / f"{role}.jsonl") if subjectOf.get(r["topic"]) == subject]
        k, rej = flt.checkRole(role, rows, config)
        for item in k:
            item["role"] = role
        kept += k
        rejected += len(rej)
    topics = sorted({i["topic"] for i in kept})
    held = {topics[-1]} if len(topics) >= 2 else set()
    #mlx needs at least two validation examples, hold out one more topic while there are fewer
    while len(topics) > len(held) + 1 and sum(1 for i in kept if i["topic"] in held) < 2:
        held.add(topics[-1 - len(held)])
    train_, valid = [], []
    for i in kept:
        (valid if i["topic"] in held else train_).append(i)
    while len(valid) < 2 and len(train_) > 2:
        valid.append(train_.pop())
    d = common.folderOf(config, "data") / subject
    common.writeJsonl(d / "train.jsonl", [{"messages": i["messages"]} for i in train_])
    common.writeJsonl(d / "valid.jsonl", [{"messages": i["messages"]} for i in valid])
    common.writeJsonl(d / "valid.meta.jsonl", [{"id": i["id"], "role": i["role"], "meta": i["meta"], "teacher": i["teacher"]} for i in valid])
    tok = sum(flt.tokenGuess(i["messages"]) for i in train_)
    stats = {"role": subject, "kept": len(kept), "rejected": rejected, "train": len(train_), "valid": len(valid), "trainTokens": tok}
    (d / "stats.json").write_text(json.dumps(stats))
    print(subject, stats)


def evaluateSubject(config, subject):
    d = common.folderOf(config, "data") / subject
    rows = common.readJsonl(d / "valid.jsonl")
    metas = common.readJsonl(d / "valid.meta.jsonl")
    models = {"student": config["export"]["namePrefix"] + subject, "base": config["base"]["ollama"], "teacher": config["teacher"]["model"]}
    out = []
    for kind in ("student", "base"):
        passed = total = 0
        speeds = []
        for role in ("tutor", "summary"):
            idx = [i for i in range(len(rows)) if metas[i]["role"] == role]
            if not idx:
                continue
            r = evaluate.heldOutRate(role, kind, models[kind], [rows[i] for i in idx], [metas[i] for i in idx], config, ollamaApi.chatStream)
            passed += r["passed"]; total += r["total"]
            if r["tps"]:
                speeds.append(r["tps"])
        res = {"subject": subject, "kind": kind, "model": models[kind], "passed": passed, "total": total, "tps": sum(speeds) / len(speeds) if speeds else 0}
        print(res)
        out.append(res)
    p = common.folderOf(config, "reports") / f"{subject}.json"
    p.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    step, subject = sys.argv[1], sys.argv[2]
    config = common.loadConfig(cfgPath)
    if step == "build":
        build(config, subject)
    elif step == "train":
        sys.exit(train.main(["--config", cfgPath, "--roles", subject]))
    elif step == "export":
        sys.exit(export.main(["--config", cfgPath, "--roles", subject, "--create"]))
    elif step == "eval":
        evaluateSubject(config, subject)
