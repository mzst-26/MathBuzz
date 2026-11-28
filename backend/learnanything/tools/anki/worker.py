#the anki worker, it runs one template to get the notes and writes the package
import json
import os
import sys

#load a template file by path
def loadTemplate(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("template", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#run the template and write deck.apkg, cards.json and result.json
def main(argv):
    paramsPath = argv[1]
    templatePath = argv[2]
    outDir = argv[3]
    sys.path.insert(0, os.path.dirname(templatePath))
    import ankikit
    with open(paramsPath, encoding="utf-8") as f:
        params = json.load(f)
    module = loadTemplate(templatePath)
    workDir = os.path.dirname(paramsPath)
    media = ankikit.loadMedia(workDir)
    plan = module.build(params, ankikit, media)
    if not plan["notes"]:
        sys.stderr.write("Error: the template made no notes\n")
        return 2
    summary = ankikit.writeDeck(plan, params, media, outDir)
    with open(os.path.join(outDir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
