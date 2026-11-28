#3dmol run file, the browser draws the model, here we put the bundled coordinates into the spec
import json
import os

here = os.path.dirname(os.path.abspath(__file__))
dataDir = os.path.join(here, "data")
#the molecules of each enantiomer pair
pairs = {"alanine": ["lAlanine", "dAlanine"], "lacticAcid": ["rLacticAcid", "sLacticAcid"]}
loaded = {}


#the bundled molecule library, read once
def library():
    if "molecules" not in loaded:
        with open(os.path.join(dataDir, "molecules.json"), encoding="utf-8") as f:
            loaded["molecules"] = json.load(f)["molecules"]
    return loaded["molecules"]


#the text of a bundled protein file
def proteinText(proteinId):
    with open(os.path.join(dataDir, "proteins", proteinId + ".pdb"), encoding="utf-8") as f:
        return f.read()


#the residue numbers in a protein file
def residueNumbers(text):
    numbers = []
    for line in text.splitlines():
        if line.startswith("ATOM"):
            number = int(line[22:26])
            if number not in numbers:
                numbers.append(number)
    return numbers


#the problems the schema cannot see
def check(call, params):
    if call["template"] == "functionalGroup":
        molecule = library()[params["molecule"]]
        if params["group"] not in molecule["groups"]:
            found = ", ".join(sorted(molecule["groups"])) or "none"
            return [f"{molecule['title']} has no {params['group']} group, it has: {found}"]
    if call["template"] == "proteinResidues":
        numbers = residueNumbers(proteinText(params["protein"]))
        problems = []
        for residue in params["residues"]:
            if residue not in numbers:
                where = f"it has {numbers[0]} to {numbers[-1]} with gaps"
                problems.append(f"residue {residue} is not in {params['protein']} ({where})")
        return problems
    return []


#one molecule entry of a spec
def moleculeEntry(key):
    molecule = library()[key]
    entry = {"id": key, "title": molecule["title"], "formula": molecule["formula"]}
    entry["mass"] = molecule["mass"]
    entry["sdf"] = molecule["sdf"]
    entry["chiral"] = molecule["chiral"]
    return entry


#swap molecule names for their data, and protein names for their pdb text
def buildSpec(call, params, spec):
    if spec["kind"] == "protein":
        spec["pdb"] = proteinText(spec["protein"])
        return spec
    names = spec.pop("molecules", [])
    pair = spec.pop("pair", None)
    if pair is not None:
        names = pairs[pair]
    entries = []
    for name in names:
        entries.append(moleculeEntry(name))
    group = spec.pop("highlightGroup", None)
    if group is not None:
        atoms = []
        for match in library()[names[0]]["groups"][group]:
            atoms.extend(match)
        entries[0]["highlight"] = atoms
        entries[0]["highlightName"] = group
    spec["molecules"] = entries
    return spec
