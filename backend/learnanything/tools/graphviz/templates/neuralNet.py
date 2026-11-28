#neural network template, one cluster per layer and every unit linked to the next layer
kindColour = {"input": 1, "hidden": 0, "output": 2}


#the graph of a layered network
def build(p, kit):
    graph = kit.newGraph(True, "dot", "LR", p.get("title", ""))
    graph["graph"]["ranksep"] = "1.2"
    graph["graph"]["splines"] = "line"
    graph["node"]["shape"] = "circle"
    graph["node"]["style"] = "filled"
    graph["node"]["fixedsize"] = "true"
    graph["node"]["width"] = "0.45"
    layers = p["layers"]
    for i in range(len(layers)):
        layer = layers[i]
        fill, stroke = kit.groupColours(kindColour[layer.get("kind", "hidden")])
        unitIds = []
        for u in range(layer["units"]):
            unitId = f"l{i}u{u}"
            unitIds.append(unitId)
            kit.addNode(graph, unitId, "", {"fillcolor": fill, "color": stroke})
        attrs = {"label": layer["name"], "color": "white", "fontsize": "11"}
        graph["clusters"].append({"attrs": attrs, "nodes": unitIds})
    for i in range(len(layers) - 1):
        for a in range(layers[i]["units"]):
            for b in range(layers[i + 1]["units"]):
                if not p["showAllEdges"] and a != b:
                    continue
                kit.addEdge(graph, f"l{i}u{a}", f"l{i + 1}u{b}", "", {"arrowhead": "none", "color": "#94a3b8"})
    return graph
