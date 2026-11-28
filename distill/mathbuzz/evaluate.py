#measure hints on test.jsonl: mlx base, mlx base+adapter, ollama qwen3:1.7b. usage: evaluate.py {base|lora|ollama} [out.json]
import json, statistics, sys, time, httpx
from common import *

mode = sys.argv[1]
rows = [json.loads(l) for l in open(Path(__file__).parent / "test.jsonl")]
model = "Qwen/Qwen3-0.6B"
adapter = str(Path(__file__).parent / "adapters")

if mode in ("base", "lora"):
    from mlx_lm import load, generate
    m, tok = load(model, adapter_path=adapter if mode == "lora" else None)

    def hint(msgs):
        p = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        return generate(m, tok, prompt=p, max_tokens=80, verbose=False)
else:
    def hint(msgs):
        body = {"model": "qwen3:1.7b", "stream": False, "think": False, "messages": msgs,
                "options": {"temperature": 0.3, "num_predict": 80}}
        return httpx.post("http://127.0.0.1:11434/api/chat", json=body, timeout=60).json()["message"]["content"]

hint(rows[0]["messages"][:2])  # warm-up, excluded from latency
res, ms = [], []
for r in rows:
    t = time.time()
    h = clean(hint(r["messages"][:2]))
    ms.append((time.time() - t) * 1000)
    meta = r["meta"]
    res.append({"qid": meta["qid"], "user": r["messages"][1]["content"], "hint": h,
                "leak": leaks(h, meta["answer"]), "one": oneSentence(h), "concept": mentions(meta["skill"], h)})
n = len(res)
summary = {"mode": mode, "n": n, "leak_rate": sum(x["leak"] for x in res) / n,
           "one_sentence_rate": sum(x["one"] for x in res) / n,
           "concept_rate": sum(x["concept"] for x in res) / n,
           "median_ms": statistics.median(ms), "good": None}
summary["good"] = summary["leak_rate"] == 0 and summary["one_sentence_rate"] >= .9 and summary["concept_rate"] >= .8 and summary["median_ms"] < 1000
print(json.dumps(summary))
out = sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).parent / f"results_{mode}.json")
json.dump({"summary": summary, "rows": res}, open(out, "w"), indent=1)
