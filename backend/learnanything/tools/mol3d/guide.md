# 3Dmol.js guide

## Overview
3Dmol.js shows rotatable 3D molecules in the student's browser. It is bundled with the app and needs no network.
You never write coordinates, SMILES or code. You pick one template and name molecules from the bundled library;
our code adds their 3D coordinates (generated with RDKit and checked) and the page draws them. The student can drag
to rotate and scroll to zoom.

The molecule library (use these exact ids): `water`, `ammonia`, `methane`, `carbonDioxide`, `hydrogenPeroxide`,
`ethane`, `propane`, `butane`, `methylpropane`, `pentane`, `ethene`, `propene`, `ethyne`, `cisBut2ene`,
`transBut2ene`, `methanol`, `ethanol`, `propan1ol`, `propan2ol`, `butan1ol`, `dimethylEther`, `methanal`, `ethanal`,
`propanone`, `methanoicAcid`, `ethanoicAcid`, `propanoicAcid`, `butanoicAcid`, `ethylEthanoate`, `methylamine`,
`ethylamine`, `ethanamide`, `urea`, `chloromethane`, `bromoethane`, `glycine`, `lAlanine`, `dAlanine`,
`rLacticAcid`, `sLacticAcid`, `benzene`, `phenol`, `cyclohexane`, `glucose`, `caffeine`, `aspirin`, `paracetamol`.
Proteins: `1A8O` (HIV capsid domain, mostly helices), `2BEG` (amyloid beta fibril, beta sheets), `1LCD` (lac
repressor headpiece bound to DNA).
If the molecule you need is not in the library, say so in words and pick the closest one that teaches the point;
never invent an id.

Colours follow the CPK convention: carbon grey, hydrogen white, oxygen red, nitrogen blue, chlorine green, bromine
dark red. Highlighted atoms are drawn in yellow.

## Action view
Shows one 3D view. Pick the template by the request:

| Request sounds like | Template |
|---|---|
| show the shape of a molecule | ballAndStick |
| how big is it, how do molecules pack | spaceFilling |
| a larger molecule, lighter view | skeletal3d |
| find the hydroxyl, ester, amine in this | functionalGroup |
| compare a series or isomers | compareMolecules |
| chirality, mirror images, R and S | enantiomers |
| cis and trans, E and Z | geometricIsomers |
| count or number the atoms | labelledAtoms |
| outer surface of a molecule | surface |
| protein structure, helices and sheets | proteinCartoon |
| active site, a residue, a mutation | proteinResidues |

## Template ballAndStick
Use for the 3D shape of one small molecule. `molecule` (library id), `labels` shows element symbols, `spin` turns
the model slowly. Good: `{"molecule": "ammonia"}` to show the trigonal pyramid. Bad: `{"molecule": "NH3"}` (use ids).

## Template spaceFilling
Use for size and packing. Atoms are spheres at their van der Waals radius, so bonds are hidden. Good: methane next to
butane in two calls to show size. Bad: using it to show bond angles (use ballAndStick).

## Template skeletal3d
Use for larger molecules. `style` is `stick` or `line`. Good: glucose ring as sticks. Bad: line style for water.

## Template functionalGroup
Use to find a group. `group` is one of `hydroxyl`, `carbonyl`, `aldehyde`, `ketone`, `carboxylicAcid`, `ester`,
`ether`, `amine`, `amide`, `alkene`, `alkyne`, `benzeneRing`, `halide`. The molecule must contain it: the call is
refused with the list of groups it does have. Note that a carboxylic acid also contains a carbonyl, an ester has a
carbonyl too, and the OH of an acid is not counted as hydroxyl.
Good: `{"molecule": "aspirin", "group": "ester"}`. Bad: `{"molecule": "propanone", "group": "aldehyde"}`.

## Template compareMolecules
Use for 2 to 4 molecules side by side in the same style. `molecules` is a list of ids, `style` is `ballAndStick`,
`stick`, `spaceFilling` or `line`. Good: the first four alcohols for a homologous series; `propan1ol` and
`propan2ol` for positional isomers. Bad: five molecules (the cap is 4).

## Template enantiomers
Use for chirality. `pair` is `alanine` (L and D) or `lacticAcid` (R and S). The stereocentre is marked with its
CIP label. Good for "why can you not superimpose your hands". Bad: asking for enantiomers of ethanol (not chiral).

## Template geometricIsomers
Use for cis and trans (Z and E) but-2-ene. No molecule choice; `labels` optional.

## Template labelledAtoms
Use to connect a model to a formula. Every atom is labelled with its element and index (C1, O2...). Good: counting
the carbons of propanoic acid. Bad: caffeine (too many labels to read).

## Template surface
Use for the outer shape. `opacity` 0.3 to 0.9 (0.6 is a good default). Good: paracetamol. Bad: methane (a sphere).

## Template proteinCartoon
Use for protein secondary structure. `protein` id, `colour`: `structure` (helices pink, sheets yellow, loops
white), `chain` or `rainbow` (N to C terminus blue to red). Good: `1A8O` to show helices, `2BEG` for sheets.

## Template proteinResidues
Use to point at residues. `residues`: 1 to 20 residue numbers that exist in the file (1A8O has 152 to 220, without 185, 214 and 215); unknown
numbers are refused with the range. They are drawn as sticks over the cartoon.

## Mistakes
- Using a formula or a name instead of a library id (`CH3OH`, `Ethanol`): write `methanol`, `ethanol`.
- Asking for a functional group the molecule does not have.
- Asking for enantiomers of a molecule with no stereocentre.
- More than four molecules in one comparison.
- Expecting reactions or animations: this tool shows still structures that the student rotates.
