# mol3d data

- `molecules.json`: 47 small molecules. 3D coordinates were generated for this app with RDKit 2025.03
  (ETKDGv3 embedding with seed 7, then MMFF94 optimisation) from the SMILES stored with each molecule, on
  21 Nov 2026. Functional groups were found with SMARTS patterns. Computed data, no third-party licence.
- `proteins/1A8O.pdb` (HIV-1 capsid C-terminal domain), `proteins/2BEG.pdb` (amyloid beta 1-42 fibril),
  `proteins/1LCD.pdb` (lac repressor headpiece bound to DNA): entries from the RCSB Protein Data Bank,
  which releases PDB data under CC0 1.0 (public domain). Copies were taken from the Biopython test suite and
  trimmed to the first model (HEADER, TITLE, HELIX, SHEET, ATOM, HETATM without water, TER).
