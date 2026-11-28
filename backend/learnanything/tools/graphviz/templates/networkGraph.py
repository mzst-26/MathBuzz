#network graph template, highlight is a path of node ids whose edges are drawn bold


#edges and the highlighted path must use known nodes
def problems(p):
    ids = []
    found = []
    for node in p["nodes"]:
        if node["id"] in ids:
            found.append(f"nodes has the id {node['id']} twice")
        ids.append(node["id"])
    refs = list(p.get("highlight", []))
    for edge in p["edges"]:
        refs.append(edge["a"])
        refs.append(edge["b"])
    for ref in refs:
        if ref not in ids:
            found.append(f"{ref} is used but not defined in nodes")
    return found


#the graph of a network
def build(p, kit):
    graph = kit.newGraph(p["directed"], p["layout"], "LR", p.get("title", ""))
    graph["node"]["shape"] = "circle"
    graph["node"]["style"] = "filled"
    path = p.get("highlight", [])
    steps = []
    for i in range(len(path) - 1):
        steps.append((path[i], path[i + 1]))
    for node in p["nodes"]:
        fill, stroke = kit.groupColours(0)
        if node["id"] in path:
            fill, stroke = kit.groupColours(2)
        kit.addNode(graph, node["id"], node.get("label") or node["id"], {"fillcolor": fill, "color": stroke})
    for edge in p["edges"]:
        label = ""
        if p["showWeights"]:
            label = f"{edge.get('weight', 0):g}"
        attrs = {}
        if (edge["a"], edge["b"]) in steps or (not p["directed"] and (edge["b"], edge["a"]) in steps):
            attrs = {"penwidth": "3", "color": "#b45309"}
        kit.addEdge(graph, edge["a"], edge["b"], label, attrs)
    return graph
