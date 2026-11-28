#manim template params on small models: the old schema (template enum, params any object) against one exact branch per
#template; run from the repo root: .venv/bin/python bench/tool_bench.py --models mathbuzz-tiny-calculus,qwen3:1.7b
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
from learnanything.ai.providers import ChatMessage
from learnanything.ai.providers import OllamaProvider
from learnanything.ai.router import Router
from learnanything.core.schema import errorText
from learnanything.core.schema import validate
from learnanything.tools.manim import run as manimRun
from learnanything.tools.router import ToolRouter

folder = root / "backend" / "learnanything" / "tools" / "manim" / "templates"
requests = [
    ("Show how y = 2x + 1 is the line y = x stretched by 2 and moved up 1.", ["functionTransform", "derivativeTangent",
                                                                             "riemannSum"]),
    ("Solve 3x - 4 = 11 step by step.", ["equationSteps", "functionTransform", "probabilityTree"]),
    ("Two coin flips: the probability of two heads.", ["probabilityTree", "equationSteps", "riemannSum"]),
    ("The area under y = x^2 from 0 to 2 with rectangles.", ["riemannSum", "functionTransform", "derivativeTangent"]),
    ("Adding the vectors (2, 1) and (1, 3).", ["vectorAddition", "matrixTransform", "functionTransform"]),
    ("The tangent to y = x^2 at x = 1.", ["derivativeTangent", "functionTransform", "riemannSum"]),
]


def card(templateId):
    data = json.loads((folder / f"{templateId}.json").read_text())
    return data


#the cards of some template ids, in order
def cardsOf(ids):
    out = []
    for i in ids:
        out.append(card(i))
    return out


#the rows of one model and schema kind
def rowsOf(rows, model, kind):
    out = []
    for r in rows:
        if r["model"] == model and r["schema"] == kind:
            out.append(r)
    return out


#how many rows have a true field, and the sum of a number field
def total(rows, field):
    n = 0
    for r in rows:
        n += int(r[field])
    return n


#the median of a number field
def median(rows, field):
    values = []
    for r in rows:
        values.append(r[field])
    values.sort()
    return values[len(values) // 2]


def oldSchema(cards):
    ids = []
    for c in cards:
        ids.append(c["id"])
    return {"title": "ToolParams", "type": "object", "required": ["template", "params"],
            "properties": {"template": {"type": "string", "enum": ids}, "params": {"type": "object"}}}


def guide(cards):
    out = []
    for c in cards:
        out.append(f"Template {c['id']}: {c['summary']} Use: {c.get('use', '')}")
        out.append(f"Example params for {c['id']}: {json.dumps(c['example'])}")
    return "\n".join(out)


class Checker:

    def __init__(self, cards):
        self.cards = {}
        for c in cards:
            self.cards[c["id"]] = c

    def run(self, value):
        c = self.cards.get(value.get("template"))
        if c is None:
            return ["template must be one of " + ", ".join(self.cards)]
        clean, errors = validate(c["schema"], value.get("params"))
        if errors:
            return ["params: " + errorText(errors)]
        problems = manimRun.check({"template": c["id"]}, clean)
        return problems


class Recorder(Router):

    def emit(self, event):
        self.events.append(event)


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", default="mathbuzz-tiny-calculus,qwen3:1.7b")
    a = p.parse_args()
    router = Recorder(OllamaProvider("http://127.0.0.1:11434"), {}, numCtx=8192)
    await router.provider.listModels()
    planner = ToolRouter(None, router)
    rows = []
    for model in a.models.split(","):
        for kind in ("old", "exact"):
            for text, ids in requests:
                cards = cardsOf(ids)
                schema = oldSchema(cards) if kind == "old" else planner.planSchema(cards)
                system = ("You fill the parameters of the Manim tool (animate). Read the guide, pick the best template "
                          "and give its params as JSON. Never write code, only values the schema allows.\n\n"
                          + guide(cards))
                router.events = []
                started = time.perf_counter()
                row = {"model": model, "schema": kind, "request": text[:40], "valid": False, "right": False}
                try:
                    reply = await router.askJson("edit", schema, [ChatMessage("system", system),
                                                 ChatMessage("user", text)], check=Checker(cards).run,
                                                 temperature=0.1, maxTokens=800, models=[model])
                    row["valid"] = True
                    row["right"] = reply["template"] == ids[0]
                except (AIUnavailable, StructuredOutputError) as error:
                    row["error"] = str(error)[:200]
                row["ms"] = round((time.perf_counter() - started) * 1000)
                row["calls"] = len(router.events)
                print(json.dumps(row), flush=True)
                rows.append(row)
    (root / "bench" / "results" / "tool_params.json").write_text(json.dumps(rows, indent=1))
    for model in a.models.split(","):
        for kind in ("old", "exact"):
            mine = rowsOf(rows, model, kind)
            print(f"{model} {kind}: valid {total(mine, 'valid')}/{len(mine)}, right template "
                  f"{total(mine, 'right')}/{len(mine)}, median {median(mine, 'ms')} ms, calls {total(mine, 'calls')}")


asyncio.run(main())
