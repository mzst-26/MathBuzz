#hierarchy template, every item sits under its parent, items without a parent are roots


#parents must exist and an item may not be its own parent
def problems(p):
    ids = []
    found = []
    for item in p["items"]:
        if item["id"] in ids:
            found.append(f"items has the id {item['id']} twice")
        ids.append(item["id"])
    for item in p["items"]:
        parent = item.get("parent", "")
        if parent == item["id"]:
            found.append(f"{item['id']} cannot be its own parent")
        elif parent and parent not in ids:
            found.append(f"parent {parent} of {item['id']} is not defined")
    return found


#the graph of a hierarchy, depth gives the colour
def build(p, kit):
    graph = kit.newGraph(True, "dot", p["direction"], p.get("title", ""))
    parents = {}
    for item in p["items"]:
        parents[item["id"]] = item.get("parent", "")
    for item in p["items"]:
        depth = 0
        node = item["id"]
        while parents.get(node) and depth < 10:
            node = parents[node]
            depth += 1
        fill, stroke = kit.groupColours(depth)
        kit.addNode(graph, item["id"], item["label"], {"fillcolor": fill, "color": stroke})
    for item in p["items"]:
        if item.get("parent"):
            kit.addEdge(graph, item["parent"], item["id"], "", {"arrowhead": "none"})
    return graph
