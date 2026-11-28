// 3Dmol renderer: draws bundled molecules (SDF from RDKit) and proteins (PDB) in WebGL. The spec carries only our
// bundled data and enum choices; labels are element symbols and numbers we make here.
import { useEffect, useRef, useState } from "react";
import { listOf, numberOf, textOf, type RendererProps } from "./types";

type Item = Record<string, unknown>;
type Mol3d = typeof import("3dmol");
// The parts of a 3Dmol viewer this file uses
interface Viewer {
  addModel(data: string, format: string): { selectedAtoms(sel: Item): { elem: string; index: number; x: number; y: number; z: number }[] };
  setStyle(sel: Item, style: Item): void;
  addStyle(sel: Item, style: Item): void;
  addLabel(text: string, options: Item): void;
  addSurface(type: unknown, style: Item, sel: Item): void;
  zoomTo(): void;
  zoom(f: number): void;
  spin(axis: string | boolean, speed?: number): void;
  render(): void;
  resize(): void;
  clear(): void;
}

let lib: Promise<Mol3d> | null = null;
function load3dmol(): Promise<Mol3d> {
  if (!lib) {
    lib = import("3dmol");
  }
  return lib;
}

const STYLES: Record<string, Item> = {
  ballAndStick: { stick: { radius: 0.14 }, sphere: { scale: 0.25 } },
  stick: { stick: { radius: 0.18 } },
  spaceFilling: { sphere: { scale: 1.0 } },
  line: { line: { linewidth: 2 } },
};

// Draw one molecule entry into a viewer
function drawMolecule(viewer: Viewer, $3Dmol: Mol3d, spec: Item, entry: Item) {
  const model = viewer.addModel(textOf(entry.sdf), "sdf");
  viewer.setStyle({}, STYLES[textOf(spec.style, "ballAndStick")] ?? STYLES.ballAndStick);
  const highlight = listOf<number>(entry.highlight).filter((n) => Number.isInteger(n));
  if (highlight.length > 0) {
    viewer.setStyle({}, { stick: { radius: 0.12, opacity: 0.6 }, sphere: { scale: 0.2, opacity: 0.6 } });
    viewer.addStyle({ index: highlight }, { stick: { radius: 0.2, color: "#f5c400" }, sphere: { scale: 0.32, color: "#f5c400" } });
  }
  const atoms = model.selectedAtoms({});
  if (spec.labels === true) {
    atoms.forEach((a, i) => {
      if (a.elem === "H" && spec.numbered !== true) {
        return;
      }
      const text = spec.numbered === true ? `${a.elem}${i + 1}` : a.elem;
      viewer.addLabel(text, { position: { x: a.x, y: a.y, z: a.z }, fontSize: 11, fontColor: "black", backgroundColor: "white", backgroundOpacity: 0.7, showBackground: true, inFront: true });
    });
  }
  if (spec.markChiral === true) {
    for (const pair of listOf<[number, string]>(entry.chiral)) {
      const atom = atoms[pair[0]];
      if (atom && (pair[1] === "R" || pair[1] === "S")) {
        viewer.addLabel(pair[1], { position: { x: atom.x, y: atom.y, z: atom.z }, fontSize: 16, fontColor: "white", backgroundColor: "#7a3cc2", inFront: true });
      }
    }
  }
  const opacity = numberOf(spec.surface, 0);
  if (opacity > 0) {
    //3Dmol builds surfaces in blob workers, which the app CSP (worker-src self) refuses, so build them on this thread
    ($3Dmol as unknown as { setSyncSurface(v: boolean): void }).setSyncSurface(true);
    viewer.addSurface(($3Dmol as unknown as { SurfaceType: { VDW: unknown } }).SurfaceType.VDW, { opacity: Math.min(0.9, opacity), color: "#9ec5e8" }, {});
  }
}

// Draw a protein entry into a viewer
function drawProtein(viewer: Viewer, spec: Item) {
  viewer.addModel(textOf(spec.pdb), "pdb");
  const colour = textOf(spec.colour, "structure");
  const cartoon: Item = colour === "rainbow" ? { color: "spectrum" } : colour === "chain" ? { colorscheme: "chain" } : { colorscheme: "ssJmol" };
  viewer.setStyle({}, { cartoon });
  viewer.addStyle({ resn: ["DA", "DC", "DG", "DT"] }, { stick: { radius: 0.15 } });
  const residues = listOf<number>(spec.highlight).filter((n) => Number.isInteger(n));
  if (residues.length > 0) {
    viewer.addStyle({ resi: residues }, { stick: { colorscheme: "orangeCarbon", radius: 0.25 } });
  }
}

// One WebGL viewer in a cell
function Cell({ spec, entry, caption }: { spec: Item; entry: Item | null; caption: string }) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    let viewer: Viewer | null = null;
    load3dmol()
      .then(($3Dmol) => {
        if (!live || !host.current) {
          return;
        }
        viewer = ($3Dmol as unknown as { createViewer(el: HTMLElement, o: Item): Viewer }).createViewer(host.current, { backgroundColor: "white", antialias: true });
        if (entry) {
          drawMolecule(viewer, $3Dmol, spec, entry);
        } else {
          drawProtein(viewer, spec);
        }
        viewer.zoomTo();
        //zoomTo leaves small molecules tiny in a wide box
        viewer.zoom(entry && numberOf(spec.surface, 0) === 0 ? 1.5 : 0.95);
        if (spec.spin === true) {
          viewer.spin("y", 0.6);
        }
        viewer.render();
      })
      .catch(() => live && setError("3D view needs WebGL, which is not available here."));
    return () => {
      live = false;
      viewer?.clear();
    };
  }, [spec, entry]);
  return (
    <figure className="la-br-mol">
      <div ref={host} className="la-br-mol-view" role="img" aria-label={`3D model of ${caption}. Drag to rotate, scroll to zoom.`} />
      <figcaption>{caption}</figcaption>
      {error ? <p className="la-br-error" role="alert">{error}</p> : null}
    </figure>
  );
}

// The caption of a molecule: its name, formula and mass
function moleculeCaption(entry: Item): string {
  const group = textOf(entry.highlightName);
  const base = `${textOf(entry.title)} (${textOf(entry.formula)}, ${numberOf(entry.mass).toFixed(1)} g/mol)`;
  return group ? `${base}: ${group} in yellow` : base;
}

export default function Mol3dView({ spec }: RendererProps) {
  if (textOf(spec.kind) === "protein") {
    return <div className="la-br-mols"><Cell spec={spec} entry={null} caption={`Protein ${textOf(spec.protein)}`} /></div>;
  }
  const entries = listOf(spec.molecules);
  return (
    <div className="la-br-mols" data-count={entries.length}>
      {entries.map((entry, i) => (
        <Cell key={textOf(entry.id) + i} spec={spec} entry={entry} caption={moleculeCaption(entry)} />
      ))}
    </div>
  );
}
