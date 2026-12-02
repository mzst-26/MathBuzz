#the rdkit worker, it runs one template on params.json and writes the svg files and result.json
import importlib.util
import json
import os
import sys

#the most heavy atoms a molecule may have
maxAtoms = 100


#load a template file by path
def loadTemplate(path):
    spec = importlib.util.spec_from_file_location("template", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#a molecule from smiles, or None with an error text
def readMolecule(smiles):
    from rdkit import Chem
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None, f"{smiles} is not a valid SMILES"
    if mol.GetNumHeavyAtoms() > maxAtoms:
        return None, f"{smiles} has more than {maxAtoms} heavy atoms"
    return mol, ""


#an svg drawing of a molecule, atoms in highlight are coloured
def drawSvg(mol, highlight=None, size=360, legend=""):
    from rdkit.Chem.Draw import rdMolDraw2D
    drawer = rdMolDraw2D.MolDraw2DSVG(size, size)
    drawer.drawOptions().legendFontSize = 18
    atoms = list(highlight or [])
    rdMolDraw2D.PrepareAndDrawMolecule(drawer, mol, legend=legend, highlightAtoms=atoms)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


#run the template and write result.json
def main(argv):
    sys.path.insert(0, os.path.dirname(argv[2]))
    with open(argv[1], encoding="utf-8") as f:
        params = json.load(f)
    module = loadTemplate(argv[2])
    outDir = argv[3]
    result = module.run(params, sys.modules[__name__], outDir)
    if result.get("error"):
        sys.stderr.write("Error: " + str(result["error"])[:300] + "\n")
        return 2
    with open(os.path.join(outDir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
