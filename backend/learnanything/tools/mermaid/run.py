#mermaid run file, the browser draws the diagram, here we only check that every link names a defined id
from learnanything.tools.safety import knownIds
from learnanything.tools.safety import uniqueIds

#how deep a mind map may go below its root
mindmapDepth = 3


#the values of one key in a list of dicts
def valuesOf(items, key):
    values = []
    for item in items:
        values.append(item.get(key))
    return values


#problems of links whose ends must be defined ids
def linkProblems(items, ids, where, fromKey="from", toKey="to"):
    problems = []
    problems.extend(knownIds(valuesOf(items, fromKey), ids, where))
    problems.extend(knownIds(valuesOf(items, toKey), ids, where))
    return problems


#problems of a flowchart
def flowchartProblems(params):
    problems = uniqueIds(params["steps"], "steps")
    ids = valuesOf(params["steps"], "id")
    problems.extend(linkProblems(params["links"], ids, "a link"))
    return problems


#problems of a sequence diagram
def sequenceProblems(params):
    problems = uniqueIds(params["actors"], "actors")
    ids = valuesOf(params["actors"], "id")
    problems.extend(linkProblems(params["messages"], ids, "a message"))
    return problems


#problems of a class diagram
def classProblems(params):
    names = valuesOf(params["classes"], "name")
    problems = []
    for name in names:
        if names.count(name) > 1 and f"classes has the name {name} twice" not in problems:
            problems.append(f"classes has the name {name} twice")
    problems.extend(linkProblems(params["relations"], names, "a relation"))
    return problems


#problems of a state diagram
def stateProblems(params):
    problems = uniqueIds(params["states"], "states")
    ids = valuesOf(params["states"], "id")
    problems.extend(knownIds([params["start"]], ids, "start"))
    problems.extend(knownIds(params["ends"], ids, "ends"))
    problems.extend(linkProblems(params["transitions"], ids, "a transition"))
    return problems


#problems of a mind map, parents must exist, come first and the tree may not be too deep
def mindmapProblems(params):
    problems = uniqueIds(params["nodes"], "nodes")
    depth = {"": 0}
    for node in params["nodes"]:
        parent = node.get("parent", "")
        if parent not in depth:
            problems.append(f"node {node['id']} names the parent {parent}, which is not defined before it")
            continue
        depth[node["id"]] = depth[parent] + 1
        if depth[node["id"]] > mindmapDepth:
            problems.append(f"node {node['id']} is more than {mindmapDepth} levels below the root")
    return problems


#problems of a gantt chart, after must name an earlier task
def ganttProblems(params):
    problems = uniqueIds(params["tasks"], "tasks")
    seen = []
    for task in params["tasks"]:
        after = task.get("after", "")
        if after and after not in seen:
            problems.append(f"task {task['id']} comes after {after}, which is not an earlier task")
        seen.append(task["id"])
    return problems


#problems of an entity relationship diagram
def erProblems(params):
    names = valuesOf(params["entities"], "name")
    problems = []
    for name in names:
        if names.count(name) > 1 and f"entities has the name {name} twice" not in problems:
            problems.append(f"entities has the name {name} twice")
    problems.extend(linkProblems(params["relations"], names, "a relation"))
    return problems


#problems of a bar or line chart, every series needs one value per label
def xyProblems(params):
    problems = []
    count = len(params["xLabels"])
    series = params["series"]
    for i in range(len(series)):
        if len(series[i]["values"]) != count:
            problems.append(f"series {i + 1} has {len(series[i]['values'])} values but there are {count} labels")
    return problems


checks = {"flowchart": flowchartProblems, "sequence": sequenceProblems, "classDiagram": classProblems,
          "stateDiagram": stateProblems, "mindmap": mindmapProblems, "gantt": ganttProblems, "erDiagram": erProblems,
          "xyChart": xyProblems}


#the problems the schema cannot see
def check(call, params):
    checker = checks.get(call["template"])
    if checker is None:
        return []
    return checker(params)
