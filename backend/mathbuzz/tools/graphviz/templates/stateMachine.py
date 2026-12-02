#state machine template, circles for states, double circles for accepting states


#the start, accepting states and transitions must name known states
def problems(p):
    ids = []
    found = []
    for state in p["states"]:
        if state["id"] in ids:
            found.append(f"states has the id {state['id']} twice")
        ids.append(state["id"])
    refs = [p["start"]]
    refs.extend(p.get("accepting", []))
    for move in p["transitions"]:
        refs.append(move["from"])
        refs.append(move["to"])
    for ref in refs:
        if ref not in ids:
            found.append(f"state {ref} is used but not defined")
    return found


#the graph of a state machine, transitions between the same pair share one arrow
def build(p, kit):
    graph = kit.newGraph(True, "dot", "LR", p.get("title", ""))
    kit.addNode(graph, "__start", "", {"shape": "point", "width": "0.12"})
    for state in p["states"]:
        shape = "circle"
        if state["id"] in p.get("accepting", []):
            shape = "doublecircle"
        label = state.get("label") or state["id"]
        kit.addNode(graph, state["id"], label, {"shape": shape, "style": "filled"})
    kit.addEdge(graph, "__start", p["start"])
    symbols = {}
    order = []
    for move in p["transitions"]:
        pair = (move["from"], move["to"])
        if pair not in symbols:
            symbols[pair] = []
            order.append(pair)
        symbols[pair].append(move["symbol"])
    for pair in order:
        kit.addEdge(graph, pair[0], pair[1], ", ".join(symbols[pair]))
    return graph
