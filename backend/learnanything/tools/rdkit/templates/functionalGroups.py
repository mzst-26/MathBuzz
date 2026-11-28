#finds common functional groups in a molecule and colours their atoms

#the groups we search for, name to smarts
groups = {"hydroxyl": "[OX2H][CX4]", "carbonyl": "[CX3]=[OX1]", "carboxylic acid": "[CX3](=O)[OX2H1]",
          "amine": "[NX3;H2,H1;!$(NC=O)]", "ester": "[#6][CX3](=O)[OX2H0][#6]", "alkene": "[CX3]=[CX3]",
          "benzene ring": "c1ccccc1", "halide": "[F,Cl,Br,I]"}


#run the template
def run(p, kit, outDir):
    from rdkit import Chem
    mol, problem = kit.readMolecule(p["smiles"])
    if mol is None:
        return {"error": problem}
    found = []
    marked = []
    for name in p["groups"]:
        pattern = Chem.MolFromSmarts(groups[name])
        hits = mol.GetSubstructMatches(pattern)
        if hits:
            found.append({"group": name, "count": len(hits)})
            for hit in hits:
                marked.extend(hit)
    with open(outDir + "/molecule.svg", "w", encoding="utf-8") as f:
        f.write(kit.drawSvg(mol, marked, 420, p["label"]))
    return {"smiles": p["smiles"], "found": found}
