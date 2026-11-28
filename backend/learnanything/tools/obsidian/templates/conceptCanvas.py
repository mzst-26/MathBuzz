#a canvas of the concept map, boxes in columns by depth and labelled arrows


#the node ids of a call
def names(p):
    found = []
    for node in p["nodes"]:
        found.append(node["id"])
    return found


#every arrow must join boxes that exist
def problems(p):
    found = []
    ids = names(p)
    for edge in p["edges"]:
        for end in (edge["from"], edge["to"]):
            if end not in ids:
                found.append(end + " is used in edges but not defined in nodes")
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.canvasFile(plan, p["moduleTitle"], p["name"], p["nodes"], p["edges"])
    return plan
