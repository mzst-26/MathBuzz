#build train/valid/test jsonl for the functions-family hint adapter, teacher = qwen2.5:14b via ollama
import json, random, httpx
from common import *

wrongs = {
 "linear-equations-1": ["19", "-5", "7", "12", "4", "6", "-19", "5x", "0", "2"],
 "linear-equations-2": ["15", "21", "54", "9", "3", "-6", "18", "0.5", "12", "7"],
 "linear-equations-3": ["11", "6.5", "22", "5", "11/2", "17", "8", "-6", "3", "9"],
 "linear-equations-4": ["15/7", "3", "-5", "11", "2", "-15", "7", "4", "9", "15"],
 "linear-equations-5": ["5", "9", "3", "1", "21", "13", "-15", "45", "7", "12"],
 "straight-lines-1": ["2", "5", "x", "-3", "6", "1/3", "3x", "0", "-2", "y"],
 "straight-lines-2": ["5", "2", "-2", "-10", "3", "0", "2x", "7", "-3", "x"],
 "straight-lines-3": ["6", "1/3", "2", "-3", "5", "1.5", "4", "12", "-6", "10"],
 "straight-lines-4": ["y = x - 1", "2*x + 1", "-2*x - 1", "y = 2x", "x = 2*y - 1", "2*x", "-1*x + 2", "x - 2", "2 - x", "2*x - 2"],
 "straight-lines-5": ["2*x + 3", "2*x", "x + 2", "3*x + 1", "2*x - 1", "4*x + 1", "x/2 + 1", "-2*x + 1", "2*x + 5", "y = 3x"],
 "functions-1": ["9", "14", "24", "11x", "5", "10", "8", "13", "7", "6"],
 "functions-2": ["9", "5", "10", "6", "-1", "2", "7", "3", "15", "4"],
 "functions-3": ["-4", "-10", "4", "-6", "8", "-2", "-12", "10", "2", "0"],
 "functions-4": ["19", "5", "9", "8", "3", "10", "2", "9.5", "17", "1"],
 "functions-5": ["6", "8", "13", "4", "12", "9", "18", "10", "5", "3"],
 "quadratics-1": ["-8", "2", "18", "13", "12", "28", "3", "5", "-3", "0"],
 "quadratics-2": ["(x + 1)*(x + 6)", "(x + 5)*(x + 6)", "(x - 2)*(x - 3)", "(x + 2)*(x - 3)", "x*(x + 11)", "(x + 5)*(x + 1)", "(x - 2)*(x + 3)", "(x + 4)*(x + 2)", "(x + 6)*(x + 6)", "(x + 3)*(x + 3)"],
 "quadratics-3": ["3", "-2", "5", "6", "-3", "1", "2.5", "0", "-5", "4"],
 "quadratics-4": ["-3", "6", "5", "1", "-6", "2", "4", "9", "-5", "0"],
 "quadratics-5": ["-3", "3", "15", "-5", "2", "1", "8", "-15", "7", "0"],
}
rng = random.Random(7)
qs = loadQuestions()
assert len(qs) == 20 and all(q["id"] in wrongs for q in qs)
ids = [q["id"] for q in qs]
#hold out by question, stratified so every skill appears in test: one test question per skill, plus 2 valid
test = {f"{s}-{n}" for s, n in zip(skillIds, [3, 5, 4, 3])}
valid = {"functions-5", "quadratics-2"}
split = {q["id"]: "test" if q["id"] in test else "valid" if q["id"] in valid else "train" for q in qs}
perQ = {"train": 14, "valid": 10, "test": 10}


def teacher(q, wrong, temp):
    body = {"model": "qwen2.5:14b", "stream": False,
            "messages": [{"role": "system", "content": systemPrompt("en")}, {"role": "user", "content": userMsg(q, wrong)}],
            "options": {"temperature": temp, "num_predict": 80}}
    r = httpx.post("http://127.0.0.1:11434/api/chat", json=body, timeout=120).json()
    return clean(r["message"]["content"])


from concurrent.futures import ThreadPoolExecutor
temps = [0.3, 0.8, 1.0, 1.0]
jobs = [(q, w, t) for q in qs for t in temps for w in wrongs[q["id"]]]
if True:  # test questions only need temps 0.3 and 0.8 first, extra passes are used when yield is low
    pass


def run(job):
    q, w, t = job
    try:
        return job, teacher(q, w, t)
    except Exception as e:
        return job, ""


with ThreadPoolExecutor(4) as ex:
    results = list(ex.map(run, jobs))
cap = {"train": 20, "valid": 10, "test": 10}
out = {"train": [], "valid": [], "test": []}
kept = {q["id"]: [] for q in qs}
stats = {"asked": len(jobs), "kept": 0}
seen = set()
for (q, w, t), h in results:  # results are in pass order, so low temperature rows come first
    sp = split[q["id"]]
    if len(kept[q["id"]]) >= cap[sp] or not h or leaks(h, q["answer"]) or not oneSentence(h) or (q["id"], h) in seen:
        continue
    seen.add((q["id"], h))
    kept[q["id"]].append(1)
    stats["kept"] += 1
    out[sp].append({"messages": [{"role": "system", "content": systemPrompt("en")},
                                 {"role": "user", "content": userMsg(q, w)},
                                 {"role": "assistant", "content": h}],
                    "meta": {"qid": q["id"], "skill": q["skill"], "answer": q["answer"]}})
for qid, k in kept.items():
    print(qid, split[qid], len(k))
for sp, rows in out.items():
    rng.shuffle(rows)
    with open(Path(__file__).parent / f"{sp}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(sp, len(rows))
print(stats)
