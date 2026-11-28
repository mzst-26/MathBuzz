#the jupyter worker, it builds a notebook from a cells file, runs it with nbclient and writes the outputs
import base64
import importlib.util
import json
import os
import sys

#seconds one cell may run
cellTimeout = 30


#the cells of a template, split at lines that start with # %%
def readCells(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    cells = []
    current = []
    for line in text.splitlines():
        if line.startswith("# %%"):
            if current:
                cells.append("\n".join(current).strip())
            current = []
            continue
        current.append(line)
    if current:
        cells.append("\n".join(current).strip())
    found = []
    for cell in cells:
        if cell:
            found.append(cell)
    return found


#a notebook dict from code cells, the first cell loads the params
def makeNotebook(cells):
    loader = "import json\nparams = json.load(open('params.json'))"
    items = []
    for code in [loader] + cells:
        items.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": code})
    spec = {"name": "python3", "display_name": "Python 3", "language": "python"}
    return {"cells": items, "metadata": {"kernelspec": spec}, "nbformat": 4, "nbformat_minor": 5}


#the text and figures of one executed notebook
def collectOutputs(notebook, outDir):
    figures = 0
    cellsOut = []
    error = ""
    for number in range(len(notebook["cells"])):
        text = ""
        for item in notebook["cells"][number].get("outputs", []):
            kind = item.get("output_type")
            if kind == "stream":
                text += "".join(item.get("text", ""))
            if kind in ("display_data", "execute_result"):
                data = item.get("data", {})
                if "image/png" in data:
                    figures += 1
                    with open(os.path.join(outDir, f"figure{figures}.png"), "wb") as f:
                        f.write(base64.b64decode(data["image/png"]))
                if "text/plain" in data and "image/png" not in data:
                    text += "".join(data["text/plain"]) + "\n"
            if kind == "error":
                error = f"cell {number}: {item.get('ename')}: {item.get('evalue')}"
                text += error + "\n"
        cellsOut.append({"cell": number, "output": text[:4000]})
    return cellsOut, figures, error


#run it all
def main(argv):
    from nbclient import NotebookClient
    from jupyter_client.manager import KernelManager
    paramsPath, templatePath, outDir = argv[1:4]
    notebook = makeNotebook(readCells(templatePath))
    import nbformat
    node = nbformat.from_dict(notebook)
    #a unix socket transport keeps the kernel off the network, which the sandbox forbids
    manager = KernelManager(kernel_name="python3")
    manager.transport = "ipc"
    client = NotebookClient(node, timeout=cellTimeout, kernel_name="python3", allow_errors=True,
                            resources={"metadata": {"path": os.path.dirname(paramsPath)}}, km=manager)
    client.execute()
    cellsOut, figures, error = collectOutputs(node, outDir)
    with open(os.path.join(outDir, "notebook.ipynb"), "w", encoding="utf-8") as f:
        nbformat.write(node, f)
    with open(os.path.join(outDir, "result.json"), "w", encoding="utf-8") as f:
        json.dump({"cells": cellsOut, "figures": figures, "error": error}, f, ensure_ascii=False)
    if error:
        sys.stderr.write("Error: " + error + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
