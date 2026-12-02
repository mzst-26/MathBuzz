#dependency graph template, arrows go from what is needed to what needs it


#dependencies must be known and the graph must have no cycle
def problems(p):
    ids = []
    found = []
    needs = {}
    for item in p["items"]:
        if item["id"] in ids:
            found.append(f"items has the id {item['id']} twice")
        ids.append(item["id"])
        needs[item["id"]] = item.get("dependsOn", [])
    for item in p["items"]:
        for dep in item.get("dependsOn", []):
            if dep not in ids:
                found.append(f"{item['id']} depends on {dep}, which is not defined")
    if found:
        return found
    done = []
    while len(done) < len(ids):
        moved = False
        for itemId in ids:
            if itemId in done:
                continue
            ready = True
            for dep in needs[itemId]:
                if dep not in done:
                    ready = False
            if ready:
                done.append(itemId)
                moved = True
        if not moved:
            return ["the dependencies form a cycle, nothing could come first"]
    return []


#the graph of dependencies
def build(p, kit):
    graph = kit.newGraph(True, "dot", p["direction"], p.get("title", ""))
    for item in p["items"]:
        fill, stroke = kit.groupColours(0)
        if item["id"] in p.get("highlight", []):
            fill, stroke = kit.groupColours(2)
        kit.addNode(graph, item["id"], item["label"], {"fillcolor": fill, "color": stroke})
    for item in p["items"]:
        for dep in item.get("dependsOn", []):
            kit.addEdge(graph, dep, item["id"])
    return graph
