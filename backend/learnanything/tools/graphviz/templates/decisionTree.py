#decision tree template, questions as rounded boxes and leaves as green ellipses


#each node has at most one parent and branches join known nodes
def problems(p):
    ids = []
    found = []
    for node in p["nodes"]:
        if node["id"] in ids:
            found.append(f"nodes has the id {node['id']} twice")
        ids.append(node["id"])
    parents = {}
    for branch in p["branches"]:
        for end in (branch["from"], branch["to"]):
            if end not in ids:
                found.append(f"{end} is used in branches but not defined in nodes")
        if branch["to"] in parents:
            found.append(f"{branch['to']} has two parents, a tree node has one")
        parents[branch["to"]] = branch["from"]
    return found


#the graph of a decision tree
def build(p, kit):
    graph = kit.newGraph(True, "dot", p["direction"], p.get("title", ""))
    for node in p["nodes"]:
        if node.get("kind", "question") == "leaf":
            fill, stroke = kit.groupColours(1)
            attrs = {"shape": "ellipse", "style": "filled", "fillcolor": fill, "color": stroke}
        else:
            fill, stroke = kit.groupColours(0)
            attrs = {"fillcolor": fill, "color": stroke}
        kit.addNode(graph, node["id"], node["label"], attrs)
    for branch in p["branches"]:
        kit.addEdge(graph, branch["from"], branch["to"], branch["label"])
    return graph
