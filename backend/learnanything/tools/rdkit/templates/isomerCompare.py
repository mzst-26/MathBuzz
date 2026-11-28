#2 to 4 molecules side by side with their formulas, to compare isomers


#run the template
def run(p, kit, outDir):
    from rdkit.Chem import rdMolDescriptors
    rows = []
    for i in range(len(p["smiles"])):
        mol, problem = kit.readMolecule(p["smiles"][i])
        if mol is None:
            return {"error": problem}
        formula = rdMolDescriptors.CalcMolFormula(mol)
        name = f"molecule{i + 1}.svg"
        with open(outDir + "/" + name, "w", encoding="utf-8") as f:
            f.write(kit.drawSvg(mol, None, 300, formula))
        rows.append({"smiles": p["smiles"][i], "formula": formula, "file": name})
    same = sameFormula(rows)
    return {"molecules": rows, "sameFormula": same}


#true when every molecule has the same formula
def sameFormula(rows):
    first = rows[0]["formula"]
    for row in rows:
        if row["formula"] != first:
            return False
    return True
