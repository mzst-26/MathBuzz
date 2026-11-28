import sympy

import mathparse
import mathsteps


#one matrix operation with exact fractions
def run(p):
    rows = []
    for row in p["matrix"]:
        values = []
        for value in row:
            values.append(sympy.nsimplify(value))
        rows.append(values)
    m = sympy.Matrix(rows)
    op = p["operation"]
    result = {"matrix": mathsteps.tex(m), "operation": op}
    if op == "transpose":
        result["result"] = mathsteps.tex(m.T)
    elif op == "rank":
        result["result"] = str(m.rank())
    elif op == "rref":
        reduced, pivots = m.rref()
        result["result"] = mathsteps.tex(reduced)
        result["pivots"] = list(pivots)
    elif op == "determinant":
        result["result"] = mathsteps.tex(m.det())
    elif op == "inverse":
        det = m.det()
        if det == 0:
            return {"error": "the determinant is 0, so the matrix has no inverse"}
        result["result"] = mathsteps.tex(m.inv())
        result["determinant"] = mathsteps.tex(det)
    else:
        pairs = []
        for value, multiplicity, vectors in m.eigenvects():
            shown = []
            for vector in vectors:
                shown.append(mathsteps.tex(vector))
            pairs.append({"value": mathsteps.tex(value), "multiplicity": multiplicity, "vectors": shown})
        result["eigen"] = pairs
        result["result"] = mathsteps.tex(m.charpoly().as_expr())
    return result
