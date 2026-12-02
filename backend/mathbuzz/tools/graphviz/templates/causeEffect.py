#causes and effect template, each category is a coloured column of causes pointing to the effect


#the graph of causes and an effect
def build(p, kit):
    graph = kit.newGraph(True, "dot", "LR")
    fill, stroke = kit.groupColours(3)
    kit.addNode(graph, "effect", p["effect"], {"fillcolor": fill, "color": stroke, "fontsize": "14", "penwidth": "2"})
    categories = p["categories"]
    for i in range(len(categories)):
        category = categories[i]
        fill, stroke = kit.groupColours(i)
        catId = f"c{i}"
        attrs = {"shape": "box", "style": "filled", "fillcolor": fill, "color": stroke}
        kit.addNode(graph, catId, category["name"], attrs)
        kit.addEdge(graph, catId, "effect", "", {"penwidth": "2", "color": stroke})
        causes = category["causes"]
        for j in range(len(causes)):
            causeId = f"c{i}x{j}"
            kit.addNode(graph, causeId, causes[j], {"style": "rounded", "color": stroke, "fillcolor": "white"})
            kit.addEdge(graph, causeId, catId, "", {"color": stroke})
    return graph
