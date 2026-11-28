#a 2d drawing of one molecule and its main properties


#run the template
def run(p, kit, outDir):
    from rdkit.Chem import Descriptors
    from rdkit.Chem import rdMolDescriptors
    mol, problem = kit.readMolecule(p["smiles"])
    if mol is None:
        return {"error": problem}
    svg = kit.drawSvg(mol, p["highlightAtoms"], 420, p["label"])
    with open(outDir + "/molecule.svg", "w", encoding="utf-8") as f:
        f.write(svg)
    return {"smiles": p["smiles"], "formula": rdMolDescriptors.CalcMolFormula(mol),
            "molecularWeight": round(Descriptors.MolWt(mol), 2), "atoms": mol.GetNumHeavyAtoms()}
