#a table of properties for up to ten molecules, no drawing


#run the template
def run(p, kit, outDir):
    from rdkit.Chem import Crippen
    from rdkit.Chem import Descriptors
    from rdkit.Chem import Lipinski
    from rdkit.Chem import rdMolDescriptors
    rows = []
    for smiles in p["smiles"]:
        mol, problem = kit.readMolecule(smiles)
        if mol is None:
            return {"error": problem}
        rows.append({"smiles": smiles, "formula": rdMolDescriptors.CalcMolFormula(mol),
                     "molecularWeight": round(Descriptors.MolWt(mol), 2), "logP": round(Crippen.MolLogP(mol), 2),
                     "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 1), "donors": Lipinski.NumHDonors(mol),
                     "acceptors": Lipinski.NumHAcceptors(mol), "rings": rdMolDescriptors.CalcNumRings(mol)})
    return {"rows": rows}
