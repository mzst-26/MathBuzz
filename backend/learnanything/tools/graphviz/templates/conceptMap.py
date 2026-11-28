#concept map template, ideas as coloured boxes with labelled arrows


#edges must join nodes that exist and ids must be unique
def problems(p):
    refs = []
    for edge in p["edges"]:
        refs.append(edge["from"])
        refs.append(edge["to"])
    return kitProblems(p["nodes"], refs)


#the shared check without the kit module, kept small on purpose
def kitProblems(nodes, refs):
    ids = []
    found = []
    for node in nodes:
        if node["id"] in ids:
            found.append(f"nodes has the id {node['id']} twice")
        ids.append(node["id"])
    for ref in refs:
        if ref not in ids:
            found.append(f"{ref} is used but not defined in nodes")
    return found


#the graph of a concept map
def build(p, kit):
    graph = kit.newGraph(True, p["layout"], "TB", p.get("title", ""))
    for node in p["nodes"]:
        fill, stroke = kit.groupColours(node.get("group", 0))
        kit.addNode(graph, node["id"], node["label"], {"fillcolor": fill, "color": stroke})
    for edge in p["edges"]:
        kit.addEdge(graph, edge["from"], edge["to"], edge.get("label", ""))
    return graph
