#binary tree template, the tree shape comes from the values and the kind
import heapq


#a bst insertion, returns the parent slot of each value position
def bstEdges(values):
    left = {}
    right = {}
    edges = []
    for i in range(1, len(values)):
        node = 0
        while True:
            if values[i] < values[node]:
                if node in left:
                    node = left[node]
                    continue
                left[node] = i
                edges.append((node, i, "L"))
                break
            if node in right:
                node = right[node]
                continue
            right[node] = i
            edges.append((node, i, "R"))
            break
    return edges


#a level order tree, the children of i are 2i+1 and 2i+2
def levelEdges(count):
    edges = []
    for i in range(1, count):
        side = "L"
        if i % 2 == 0:
            side = "R"
        edges.append(((i - 1) // 2, i, side))
    return edges


#the graph of a binary tree, invisible nodes keep left and right children on their side
def build(p, kit):
    values = list(p["values"])
    if p["kind"] == "minHeap":
        heapq.heapify(values)
    if p["kind"] == "bst":
        edges = bstEdges(values)
    else:
        edges = levelEdges(len(values))
    graph = kit.newGraph(True, "dot", "TB")
    graph["node"]["shape"] = "circle"
    graph["node"]["style"] = "filled"
    for i in range(len(values)):
        fill, stroke = kit.groupColours(0)
        if values[i] in p.get("highlight", []):
            fill, stroke = kit.groupColours(2)
        kit.addNode(graph, f"n{i}", str(values[i]), {"fillcolor": fill, "color": stroke})
    sides = {}
    for parent, child, side in edges:
        if parent not in sides:
            sides[parent] = []
        sides[parent].append(side)
        kit.addEdge(graph, f"n{parent}", f"n{child}", "", {"arrowhead": "none"})
    for parent in sides:
        if len(sides[parent]) == 1:
            ghost = f"g{parent}"
            kit.addNode(graph, ghost, "", {"style": "invis"})
            kit.addEdge(graph, f"n{parent}", ghost, "", {"style": "invis"})
    return graph
