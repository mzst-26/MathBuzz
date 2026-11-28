#flowchart template, the shape of each step comes from its kind
shapes = {"start": "oval", "end": "oval", "step": "box", "decision": "diamond", "io": "parallelogram"}
styles = {"start": "filled", "end": "filled", "step": "rounded,filled", "decision": "filled", "io": "filled"}
fillIndex = {"start": 1, "end": 1, "step": 0, "decision": 2, "io": 4}


#links must join steps that exist, a decision needs two ways out
def problems(p):
    ids = []
    found = []
    for step in p["steps"]:
        if step["id"] in ids:
            found.append(f"steps has the id {step['id']} twice")
        ids.append(step["id"])
    outs = {}
    for link in p["links"]:
        for end in (link["from"], link["to"]):
            if end not in ids:
                found.append(f"{end} is used in links but not defined in steps")
        outs[link["from"]] = outs.get(link["from"], 0) + 1
    for step in p["steps"]:
        if step.get("kind") == "decision" and outs.get(step["id"], 0) < 2:
            found.append(f"decision {step['id']} needs at least two links out (yes and no)")
    return found


#the graph of a flowchart
def build(p, kit):
    graph = kit.newGraph(True, "dot", p["direction"], p.get("title", ""))
    for step in p["steps"]:
        kind = step.get("kind", "step")
        fill, stroke = kit.groupColours(fillIndex[kind])
        attrs = {"shape": shapes[kind], "style": styles[kind], "fillcolor": fill, "color": stroke}
        kit.addNode(graph, step["id"], step["label"], attrs)
    for link in p["links"]:
        kit.addEdge(graph, link["from"], link["to"], link.get("label", ""))
    return graph
