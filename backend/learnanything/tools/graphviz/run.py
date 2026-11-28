#graphviz run file, the template turns json into a graph and our code writes the dot text, never the model
import importlib.util
import os

from learnanything.tools.safety import dotQuote

here = os.path.dirname(os.path.abspath(__file__))
templatesDir = os.path.join(here, "templates")
#the only attributes dot ever sees, file reading ones like image, shapefile, fontpath are never written
allowedAttrs = set("""label shape style fillcolor color fontcolor fontname fontsize rankdir penwidth arrowhead
arrowtail dir rank splines nodesep ranksep peripheries width height fixedsize xlabel constraint weight labelloc
labeljust bgcolor margin pad overlap concentrate sep minlen headlabel taillabel""".split())
engines = ("dot", "neato", "fdp", "circo", "twopi")
maxNodes = 200
maxEdges = 400
loaded = {}


#a template or helper module, loaded once from the templates folder
def templateModule(name):
    if name in loaded:
        return loaded[name]
    path = os.path.join(templatesDir, name + ".py")
    spec = importlib.util.spec_from_file_location(f"learnanything.tools.plugins.graphviz_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loaded[name] = module
    return module


#an attribute list in brackets, unknown attributes are dropped
def attrText(attrs):
    parts = []
    for key in sorted(attrs or {}):
        if key not in allowedAttrs:
            continue
        parts.append(f"{key}={dotQuote(attrs[key])}")
    if not parts:
        return ""
    return " [" + ", ".join(parts) + "]"


#the dot text of a graph dict made by a template
def renderDot(graph):
    arrow = "->"
    lines = ["digraph G {"]
    if not graph.get("directed", True):
        arrow = "--"
        lines = ["graph G {"]
    lines.append("  graph" + attrText(graph.get("graph")) + ";")
    lines.append("  node" + attrText(graph.get("node")) + ";")
    lines.append("  edge" + attrText(graph.get("edge")) + ";")
    clusters = graph.get("clusters", [])
    for i in range(len(clusters)):
        cluster = clusters[i]
        name = f"cluster_{i}"
        #a plain subgraph only groups ranks, a cluster also draws a box
        if cluster.get("cluster") is False:
            name = f"group_{i}"
        lines.append(f"  subgraph {name} {{")
        lines.append("    graph" + attrText(cluster.get("attrs")) + ";")
        for nodeId in cluster.get("nodes", []):
            lines.append("    " + dotQuote(nodeId) + ";")
        lines.append("  }")
    for node in graph.get("nodes", [])[:maxNodes]:
        lines.append("  " + dotQuote(node["id"]) + attrText(node.get("attrs")) + ";")
    for edge in graph.get("edges", [])[:maxEdges]:
        line = "  " + dotQuote(edge["from"]) + " " + arrow + " " + dotQuote(edge["to"]) + attrText(edge.get("attrs"))
        lines.append(line + ";")
    lines.append("}")
    return "\n".join(lines) + "\n"


#the graph of a call built by its template
def buildGraph(action, params):
    kit = templateModule("gvkit")
    module = templateModule(action["template"])
    return module.build(params, kit)


#the dot text of a call
def dotText(action, params):
    return renderDot(buildGraph(action, params))


#problems the schema cannot see, such as edges to nodes that do not exist
def check(action, params):
    module = templateModule(action["template"])
    finder = getattr(module, "problems", None)
    if finder is None:
        return []
    return finder(params)


#write the dot file and return the dot command
def buildCommand(action, params, workDir):
    graph = buildGraph(action, params)
    engine = graph.get("engine", "dot")
    if engine not in engines:
        engine = "dot"
    dotPath = os.path.join(workDir, "out", "diagram.dot")
    with open(dotPath, "w", encoding="utf-8") as f:
        f.write(renderDot(graph))
    svgPath = os.path.join(workDir, "out", "diagram.svg")
    pngPath = os.path.join(workDir, "out", "diagram.png")
    return ["dot", "-K" + engine, "-Tsvg", "-o", svgPath, "-Tpng", "-o", pngPath, dotPath]


#the svg, the png and the dot source
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in ("diagram.svg", "diagram.png", "diagram.dot"):
        path = os.path.join(out, name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            files.append(path)
    if not os.path.exists(os.path.join(out, "diagram.svg")):
        return {"files": [], "result": None, "error": "Graphviz made no SVG."}
    return {"files": files, "result": None}
