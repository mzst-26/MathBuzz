#measures local ollama hint latency, model and answer leaks for sample wrong answers
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from learnanything.mathbuzz import diagnostic, hint

samples = [("fractions-1", "2/6"), ("linear-equations-3", "11"), ("negatives-4", "-17"),
           ("quadratics-2", "x^2+6"), ("indices-3", "9")]
rows, leaked = [], 0
questions = diagnostic.questionsById()
for round_ in range(2):
    for qid, wrong in samples:
        q = questions[qid]
        out = hint.makeHint(q, wrong, "en")
        leak = hint.leaks(out["hint"], q["answer"])
        leaked += leak
        rows.append((qid, wrong, out))
        print(f"{qid:20} {out['model']!s:12} {out['source']:7} {out['ms']:6} ms leak={leak} | {out['hint']}")
times = [r[2]["ms"] for r in rows]
print(f"\nmodel={rows[0][2]['model']} median={statistics.median(times)} ms max={max(times)} ms "
      f"leaks={leaked} model_source={sum(r[2]['source'] == 'model' for r in rows)}/{len(rows)}")
