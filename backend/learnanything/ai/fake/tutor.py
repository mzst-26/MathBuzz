#fake replies of the tutor area, Draw it answers with a small chart that fits the words of the request
from .words import keywords


#one chart, a flow for a process, bars for a comparison, else a curve
def drawSpec(request):
    user = request["user"].lower()
    words = keywords(request["user"], 3) or ["idea"]
    if "loop" in user or "process" in user or "steps" in user:
        return {"type": "flow", "title": "How it goes", "nodes": ["Start", words[0].capitalize(), "Result"],
                "edges": [[0, 1, "first"], [1, 2, "then"]]}
    if "compare" in user or "count" in user:
        return {"type": "bars", "title": "Compared", "labels": ["one", "two", "three"], "values": [3, 5, 2]}
    return {"type": "function", "title": f"A picture of {words[0]}", "expr": "1/(1+exp(-x))", "x": [-6, 6],
            "xlabel": "x", "ylabel": "y"}


responders = {"DrawSpec": drawSpec}
