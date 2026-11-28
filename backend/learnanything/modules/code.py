#the verify step for code in a section draft, python must compile and exercise tests must be useful
from .common import cleanLang


#true for python
def isPython(lang):
    return cleanLang(lang) == "python"


#the syntax error of python code, None when it compiles, nothing is run here
def syntaxError(code):
    try:
        compile(code, "code", "exec")
        return None
    except SyntaxError as error:
        return f"line {error.lineno}: {error.msg}"
    except ValueError as error:
        return str(error)


#the problems of python code in a block or visual, an empty list when it compiles
def compileProblems(where, label, lang, code):
    if not isPython(lang):
        return []
    err = syntaxError(code)
    if err:
        return [f"{where} ({label}): syntax error {err}"]
    return []


#run the tests in the sandbox, a stand in result when the code could not be run
async def runOrError(code, pairs, sandbox):
    from ..orchestrator.exercises import runPython
    result = await runPython(code, pairs, sandbox)
    if result is None:
        return {"error": "not run", "tests": []}
    return result


#the results of a run by test name
def byName(result):
    out = {}
    for t in result.get("tests", []):
        out[t["name"]] = t
    return out


#keep the tests that pass on the solution and fail on the starter, returns the problems found
async def exerciseProblems(b, where, final, sandbox):
    err = syntaxError(b["solution"])
    if err:
        if final:
            b["tests"] = []
            b["test_names"] = []
        return [f"{where} (exercise): the solution has a syntax error {err}"]
    pairs = list(zip(b["test_names"], b["tests"]))
    onSolution = await runOrError(b["solution"], pairs, sandbox)
    onStarter = await runOrError(b["starter"], pairs, sandbox)
    solution = byName(onSolution)
    starter = byName(onStarter)
    keep = []
    report = []
    for name, body in pairs:
        rs = solution.get(name)
        rt = starter.get(name)
        if onSolution.get("error"):
            report.append(f"{name}: the solution fails to run ({onSolution['error'][:160]})")
        elif not rs or not rs["ok"]:
            report.append(f"{name}: FAILS on your own solution ({(rs or {}).get('output', '')[:160]})")
        elif rt and rt["ok"] and not onStarter.get("error"):
            report.append(f"{name}: already passes on the starter, so it tests nothing")
        else:
            keep.append((name, body))
    if keep and (len(keep) < len(pairs) or final):
        names = []
        tests = []
        for name, body in keep:
            names.append(name)
            tests.append(body)
        b["test_names"] = names
        b["tests"] = tests
    if keep:
        return []
    if final:
        #review only rather than a test the solution fails
        b["tests"] = []
        b["test_names"] = []
        return []
    return [f"{where} (exercise): no test both passes on the solution and fails on the starter. "
            + " | ".join(report)[:1200]]


#verify the code of a section draft, model written code only ever runs in the os sandbox
#without a working sandbox an exercise becomes review only, with final an exercise left with no test does too
async def checkCode(d, final, sandbox=None):
    runnable = sandbox is not None and await sandbox.ready()
    problems = []
    panel = d["panel"]
    if panel["kind"] == "code":
        problems.extend(compileProblems("panel", "code visual", panel["lang"], panel["code"]))
    for i in range(len(d["steps"])):
        blocks = d["steps"][i]["blocks"]
        for j in range(len(blocks)):
            b = blocks[j]
            where = f"steps[{i}].blocks[{j}]"
            if b["type"] == "code":
                problems.extend(compileProblems(where, "code", b["lang"], b["code"]))
            elif b["type"] == "visual" and b["visual"]["kind"] == "code":
                problems.extend(compileProblems(where, "visual code", b["visual"]["lang"], b["visual"]["code"]))
            elif b["type"] == "exercise" and isPython(b["lang"]) and b["tests"]:
                if not runnable:
                    #review only, model written code never runs outside the sandbox
                    b["tests"] = []
                    b["test_names"] = []
                    continue
                problems.extend(await exerciseProblems(b, where, final, sandbox))
    return problems
