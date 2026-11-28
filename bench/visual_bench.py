#scene visual validity and latency on small models: pick a recipe then fill its slots, like scenes.makeScene
#from the repo root: .venv/bin/python bench/visual_bench.py --models mathbuzz-tiny-calculus,qwen3:1.7b --label x
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "backend"))

from learnanything.ai.errors import AIUnavailable
from learnanything.ai.errors import StructuredOutputError
from learnanything.ai.providers import OllamaProvider
from learnanything.ai.router import Router
from learnanything.ai.scene_roles import fillMessages
from learnanything.ai.scene_roles import pickMessages
from learnanything.ai.scene_roles import pickSchema
from learnanything.modules.visuals import cleanScene
from learnanything.orchestrator import recipes
from learnanything.orchestrator.scenes import PickCheck
from learnanything.orchestrator.scenes import SlotCheck

steps = [
    ("Straight lines", "Gradient", "Finding the gradient", "a line through two points with rise over run",
     "The gradient of a straight line is rise over run. Through (1, 2) and (3, 6) the rise is 4 and the run is 2, "
     "so the gradient is 4 / 2 = 2."),
    ("Solving equations", "Linear equations", "Solve 2x + 3 = 11", "the equation solved step by step",
     "To solve 2x + 3 = 11, subtract 3 from both sides to get 2x = 8, then divide both sides by 2 to get x = 4."),
    ("Fractions", "Adding fractions", "Adding 1/4 and 1/2", "two fractions with a common denominator",
     "To add 1/4 and 1/2, write 1/2 as 2/4. Then 1/4 + 2/4 = 3/4. The denominators must match before adding."),
    ("Percentages", "Percentage of an amount", "20% of 150", "a calculation of a percentage",
     "20% means 20 out of 100. To find 20% of 150, multiply 150 by 0.2 to get 30."),
    ("Quadratics", "Factorising", "Roots of x^2 - 5x + 6", "the parabola crossing the x axis at its roots",
     "The quadratic x^2 - 5x + 6 factorises as (x - 2)(x - 3), so it equals zero when x = 2 or x = 3."),
    ("Statistics", "Averages", "The mean of a data set", "adding the values and dividing by how many",
     "The mean of 4, 7, 9 and 12 is the total 32 divided by the count 4, which is 8."),
]


class Recorder(Router):

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.events = []

    def emit(self, event):
        self.events.append(event)


async def one(router, model, step):
    moduleTitle, heading, title, picture, text = step
    allowed = recipes.allowedRecipes(f"{title}\n{picture}\n{text}", ["teach"])
    row = {"model": model, "step": title, "recipe": "", "pick": False, "fill": False, "valid": False,
           "firstTry": False, "calls": 0, "ms": 0, "error": ""}
    router.events = []
    started = time.perf_counter()
    vlog = []
    try:
        pick = await router.askJson("scene", pickSchema(allowed), pickMessages(moduleTitle, heading, title, picture,
                                    text, allowed), check=PickCheck(allowed).run, temperature=0.2, maxTokens=64,
                                    models=[model])
        rid = str(pick.get("recipe", ""))
        row["recipe"] = rid
        row["pick"] = bool(recipes.recipe(rid))
        mark = len(router.events)
        slots = await router.askJson("scene", recipes.slotSchema(rid, "SceneSlots"),
                                     fillMessages(rid, moduleTitle, heading, title, picture, text),
                                     check=SlotCheck(rid).run, temperature=0.3, maxTokens=1600, models=[model])
        row["fill"] = True
        row["firstTry"] = len(router.events) - mark == 1
        row["valid"] = cleanScene(rid, slots, picture, "", vlog) is not None
    except (AIUnavailable, StructuredOutputError) as error:
        row["error"] = str(error)[:240]
    row["ms"] = round((time.perf_counter() - started) * 1000)
    row["calls"] = len(router.events)
    return row


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", default="mathbuzz-tiny-calculus,qwen3:1.7b")
    p.add_argument("--label", default="run")
    p.add_argument("--repeat", type=int, default=1)
    a = p.parse_args()
    router = Recorder(OllamaProvider("http://127.0.0.1:11434"), {}, numCtx=8192)
    #the provider learns which models can think, so think=False reaches qwen3 like in the app
    await router.provider.listModels()
    rows = []
    for model in a.models.split(","):
        for _ in range(a.repeat):
            for step in steps:
                r = await one(router, model, step)
                print(json.dumps(r), flush=True)
                rows.append(r)
    out = root / "bench" / "results" / f"visual_{a.label}.json"
    out.write_text(json.dumps(rows, indent=1))
    for model in a.models.split(","):
        mine = []
        for r in rows:
            if r["model"] == model:
                mine.append(r)
        valid = 0
        first = 0
        calls = 0
        ms = []
        for r in mine:
            valid += int(r["valid"])
            first += int(r["firstTry"] and r["valid"])
            calls += r["calls"]
            ms.append(r["ms"])
        ms.sort()
        print(f"{a.label} {model}: valid {valid}/{len(mine)}, first-try {first}/{len(mine)}, "
              f"median {ms[len(ms) // 2]} ms, calls {calls}")


asyncio.run(main())
