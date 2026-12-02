#food web template, producers at the bottom, arrows point from food to eater as energy flows that way


#eats must name known species
def problems(p):
    ids = []
    found = []
    for item in p["species"]:
        if item["id"] in ids:
            found.append(f"species has the id {item['id']} twice")
        ids.append(item["id"])
    for link in p["eats"]:
        for end in (link["eater"], link["eaten"]):
            if end not in ids:
                found.append(f"{end} is used in eats but not defined in species")
    return found


#the graph of a food web with one rank per trophic level
def build(p, kit):
    graph = kit.newGraph(True, "dot", "BT", p.get("title", ""))
    levels = {}
    for item in p["species"]:
        fill, stroke = kit.groupColours(item["level"])
        kit.addNode(graph, item["id"], item["label"], {"fillcolor": fill, "color": stroke})
        if item["level"] not in levels:
            levels[item["level"]] = []
        levels[item["level"]].append(item["id"])
    for level in sorted(levels):
        graph["clusters"].append({"attrs": {"rank": "same"}, "nodes": levels[level], "cluster": False})
    for link in p["eats"]:
        kit.addEdge(graph, link["eaten"], link["eater"])
    return graph
