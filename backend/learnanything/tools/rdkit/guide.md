# RDKit guide

## Overview
RDKit reads a molecule from a SMILES string, for example ethanol `CCO`, benzene `c1ccccc1`, acetic acid `CC(=O)O`, aspirin `CC(=O)Oc1ccccc1C(=O)O`. You never write drawing code. Use only SMILES you are sure of; if the student gives a name you cannot turn into SMILES with certainty, say so instead of guessing. Results are for learning, never for medical or safety decisions.

## Action molecule
Draws or analyses molecules written as SMILES. The call fails with `... is not a valid SMILES` when RDKit cannot read it: repair the SMILES and try again once. Limits: 200 characters and 100 heavy atoms per molecule.

## Template molecule2d
Params: `smiles`, `label` (optional text under the drawing), `highlightAtoms` (optional atom numbers counted from 0 in the order of the SMILES). Good: `{"smiles": "CCO", "label": "Ethanol"}`.

## Template descriptorTable
Params: `smiles` 1 to 10. Returns rows of numbers, no picture.

## Template isomerCompare
Params: `smiles` 2 to 4. `sameFormula` in the result is true for isomers. Good: butane `CCCC` and isobutane `CC(C)C`.

## Template functionalGroups
Params: `smiles`, `groups` from the list (hydroxyl, carbonyl, carboxylic acid, amine, ester, alkene, benzene ring, halide), `label`. Groups found are coloured and counted.

## Mistakes
1. A wrong SMILES (unclosed brackets or ring numbers): it is refused with the text.
2. Guessing SMILES for unusual names.
3. Big molecules such as proteins: not supported, over 100 heavy atoms.
4. Spaces or names in the `smiles` field.
