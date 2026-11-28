#the sympy worker, it runs one template in its own process so slow or unsafe maths cannot hurt the app
import importlib.util
import json
import os
import sys


#load a template file by path
def loadTemplate(path):
    spec = importlib.util.spec_from_file_location("template", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#run the template and write result.json and an optional plot.svg
def main(argv):
    paramsPath = argv[1]
    templatePath = argv[2]
    outDir = argv[3]
    sys.path.insert(0, os.path.dirname(templatePath))
    with open(paramsPath, encoding="utf-8") as f:
        params = json.load(f)
    module = loadTemplate(templatePath)
    result = module.run(params)
    if result.get("error"):
        sys.stderr.write("Error: " + str(result["error"])[:300] + "\n")
        return 2
    svg = result.pop("svg", None)
    if svg:
        with open(os.path.join(outDir, "plot.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
    with open(os.path.join(outDir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
