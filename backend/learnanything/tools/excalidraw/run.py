#excalidraw run file, the browser lays out the board, here we check that arrows and parents name real boxes
from learnanything.tools.safety import knownIds
from learnanything.tools.safety import uniqueIds


#the problems the schema cannot see
def check(call, params):
    template = call["template"]
    problems = []
    if template == "conceptSketch":
        problems.extend(uniqueIds(params["boxes"], "boxes"))
        ids = []
        for item in params["boxes"]:
            ids.append(item["id"])
        ends = []
        for arrow in params["arrows"]:
            ends.append(arrow["from"])
            ends.append(arrow["to"])
        problems.extend(knownIds(ends, ids, "an arrow"))
    if template == "treeSketch":
        problems.extend(uniqueIds(params["nodes"], "nodes"))
        seen = []
        roots = 0
        for node in params["nodes"]:
            parent = node.get("parent", "")
            if parent == "":
                roots += 1
            elif parent not in seen:
                problems.append(f"node {node['id']} names the parent {parent}, which is not defined before it")
            seen.append(node["id"])
        if roots != 1:
            problems.append(f"a tree needs exactly one root (a node with parent empty), it has {roots}")
    return problems
