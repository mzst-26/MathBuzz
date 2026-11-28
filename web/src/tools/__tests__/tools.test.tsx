import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { artifactUrl, blockFromJob, posterFile, primaryFile, viewKind, type ToolCatalogue, type ToolJob } from "../api";
import { ArtifactView, ResultView } from "../ArtifactView";
import { boundsOf, buildScene, parseGlb, readAccessor } from "../glb";
import { ToolsPanel } from "../ToolsPanel";
import { pollJob } from "../useToolJob";
import { dragOrbit, orbitPosition, zoomOrbit } from "../viewer3d";

const HASH = "a".repeat(64);

function doc(html: string): HTMLDivElement {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d;
}

function job(status: ToolJob["status"], extra: Partial<ToolJob> = {}): ToolJob {
  return {
    id: "j1", tool: "graphviz", action: "draw", template: "conceptMap", quality: "preview", cost: "fast", status,
    progress: 0, message: "", error: null, cached: false, artifact: null, ...extra,
  };
}

// A GLB with one triangle: positions interleaved with a padding float (stride 16), 16 bit indices, a red material
function triangleGlb(): ArrayBuffer {
  const json = {
    asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }],
    nodes: [{ mesh: 0, translation: [1, 0, 0], name: "tri" }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1, material: 0 }] }],
    materials: [{ pbrMetallicRoughness: { baseColorFactor: [1, 0, 0, 1], metallicFactor: 0, roughnessFactor: 0.5 } }],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 3, type: "VEC3" },
      { bufferView: 1, componentType: 5123, count: 3, type: "SCALAR" },
    ],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 48, byteStride: 16 }, { buffer: 0, byteOffset: 48, byteLength: 6 }],
    buffers: [{ byteLength: 56 }],
  };
  const bin = new ArrayBuffer(56);
  const floats = new Float32Array(bin, 0, 12);
  floats.set([0, 0, 0, 9, 2, 0, 0, 9, 0, 2, 0, 9]);
  new Uint16Array(bin, 48, 3).set([0, 1, 2]);
  let text = JSON.stringify(json);
  while (text.length % 4 !== 0) {
    text += " ";
  }
  const jsonBytes = new TextEncoder().encode(text);
  const total = 12 + 8 + jsonBytes.length + 8 + bin.byteLength;
  const out = new ArrayBuffer(total);
  const view = new DataView(out);
  view.setUint32(0, 0x46546c67, true);
  view.setUint32(4, 2, true);
  view.setUint32(8, total, true);
  view.setUint32(12, jsonBytes.length, true);
  view.setUint32(16, 0x4e4f534a, true);
  new Uint8Array(out, 20, jsonBytes.length).set(jsonBytes);
  const binStart = 20 + jsonBytes.length;
  view.setUint32(binStart, bin.byteLength, true);
  view.setUint32(binStart + 4, 0x004e4942, true);
  new Uint8Array(out, binStart + 8, bin.byteLength).set(new Uint8Array(bin));
  return out;
}

describe("artefact helpers", () => {
  it("builds safe artefact URLs only", () => {
    expect(artifactUrl(HASH, "plot.svg")).toBe(`/api/artifacts/${HASH}/plot.svg`);
    expect(artifactUrl(HASH, "../x.svg")).toBe("");
    expect(artifactUrl("abc", "plot.svg")).toBe("");
  });

  it("shows a model first, then a video, then SVG before PNG", () => {
    expect(primaryFile(["still.png", "model.glb"])).toBe("model.glb");
    expect(primaryFile(["diagram.png", "diagram.svg", "diagram.dot"])).toBe("diagram.svg");
    expect(primaryFile(["animation.mp4"])).toBe("animation.mp4");
    expect(primaryFile(["result.json"])).toBeNull();
    expect(posterFile(["model.glb", "still.png"])).toBe("still.png");
    expect(viewKind("a.webm")).toBe("video");
  });

  it("turns a finished job into the visual block contract", () => {
    const done = job("done", { artifact: { hash: HASH, files: [{ name: "diagram.svg", mime: "image/svg+xml", size: 9 }], result: null, log: "" } });
    expect(blockFromJob(done, { a: 1 })).toEqual({
      kind: "artifact", tool: "graphviz", action: "draw", template: "conceptMap", params: { a: 1 },
      artifact: { hash: HASH, files: ["diagram.svg"] },
    });
    expect(blockFromJob(job("running"), {})).toBeNull();
  });
});

describe("pollJob", () => {
  it("follows a job until it is done with a growing delay", async () => {
    const replies = [job("running"), job("done")];
    const delays: number[] = [];
    const seen: string[] = [];
    const last = await pollJob(job("queued"), {
      fetchJob: async () => replies.shift()!,
      sleep: async (ms) => { delays.push(ms); },
      onUpdate: (j) => { seen.push(j.status); },
      cancelled: () => false,
    });
    expect(last?.status).toBe("done");
    expect(seen).toEqual(["queued", "running", "done"]);
    expect(delays[1]).toBeGreaterThan(delays[0]);
  });

  it("gives up after repeated network errors and stops when cancelled", async () => {
    const deps = {
      fetchJob: async () => { throw new Error("offline"); },
      sleep: async () => {},
      onUpdate: () => {},
      cancelled: () => false,
    };
    expect(await pollJob(job("queued"), deps)).toBeNull();
    expect(await pollJob(job("queued"), { ...deps, cancelled: () => true })).toBeNull();
  });
});

describe("GLB reader", () => {
  it("parses chunks and de-interleaves strided data", () => {
    const parsed = parseGlb(triangleGlb());
    const positions = readAccessor(parsed, 0);
    expect(Array.from(positions.array)).toEqual([0, 0, 0, 2, 0, 0, 0, 2, 0]);
    expect(Array.from(readAccessor(parsed, 1).array)).toEqual([0, 1, 2]);
  });

  it("refuses files that are not GLB", () => {
    expect(() => parseGlb(new ArrayBuffer(8))).toThrow(/size/);
    expect(() => parseGlb(new ArrayBuffer(40))).toThrow(/glTF/);
  });

  it("builds a three.js scene with transforms and colours", async () => {
    const T = await import("../../kit/vendor/three/three.min.mjs");
    const root = buildScene(T, parseGlb(triangleGlb()));
    const node = root.children[0];
    expect(node.position.x).toBe(1);
    const mesh = node.children[0].children[0];
    expect(mesh.geometry.getAttribute("position").count).toBe(3);
    expect(mesh.material.color.r).toBeCloseTo(1);
    expect(mesh.material.color.g).toBeCloseTo(0);
    const bounds = boundsOf(T, root);
    expect(bounds.centre[0]).toBeCloseTo(2);
    expect(bounds.radius).toBeGreaterThan(1);
  });
});

describe("orbit", () => {
  it("keeps the camera away from the poles and within zoom limits", () => {
    const start = { theta: 0, phi: 1, distance: 5 };
    expect(dragOrbit(start, 0, 10000).phi).toBeGreaterThan(0);
    expect(dragOrbit(start, 0, -10000).phi).toBeLessThan(Math.PI);
    expect(zoomOrbit(start, 100000, 2, 20).distance).toBe(20);
    expect(zoomOrbit(start, -100000, 2, 20).distance).toBe(2);
    const p = orbitPosition({ theta: 0, phi: Math.PI / 2, distance: 3 }, [1, 1, 1]);
    expect(p[2]).toBeCloseTo(4);
  });
});

describe("ArtifactView", () => {
  it("shows an SVG diagram as an image with download links", () => {
    const d = doc(renderToString(
      <ArtifactView block={{ kind: "artifact", tool: "graphviz", action: "draw", template: "conceptMap", params: {}, artifact: { hash: HASH, files: ["diagram.svg", "diagram.png"] } }} />,
    ));
    expect(d.querySelector("img")?.getAttribute("src")).toBe(`/api/artifacts/${HASH}/diagram.svg`);
    expect(d.querySelectorAll(".la-art-files a").length).toBe(2);
    expect(d.querySelector("figure")?.getAttribute("data-kind")).toBe("image");
  });

  it("shows a video with controls", () => {
    const d = doc(renderToString(
      <ArtifactView artifact={{ hash: HASH, files: [{ name: "animation.mp4", mime: "video/mp4", size: 3 }], result: null, log: "" }} tool="manim" />,
    ));
    expect(d.querySelector("video")?.hasAttribute("controls")).toBe(true);
  });

  it("shows a SymPy check with its verdict, steps and LaTeX", () => {
    const d = doc(renderToString(
      <ResultView result={{ equal: false, method: "the two sides give different numbers", counterexample: { x: 1.5 }, steps: [{ rule: "power rule", latex: "x^2" }] }} />,
    ));
    expect(d.textContent).toContain("Not equal");
    expect(d.querySelector(".la-art-verdict")?.classList.contains("no")).toBe(true);
    expect(d.querySelector(".katex")).not.toBeNull();
    expect(d.textContent).toContain("power rule");
  });

  it("escapes printed output", () => {
    const d = doc(renderToString(<ResultView result={{ output: "<script>alert(1)</script>" }} />));
    expect(d.querySelector("script")).toBeNull();
    expect(d.querySelector("pre")?.textContent).toContain("<script>");
  });
});

describe("ToolsPanel", () => {
  const catalogue: ToolCatalogue = {
    problems: [],
    sandbox: { mode: "review", detail: "", toolHook: false },
    tools: [
      { id: "octave", name: "GNU Octave", licence: "GPL-3.0", homepage: "https://octave.org", summary: "", adds: "Runs code.", installed: true, version: "11.3.0", missing: [], install: { mac: "brew install octave", linux: "sudo apt install octave", notes: "" }, cost: "medium", sandbox: "required", subjects: [], outputs: [], actions: [{ id: "run", summary: "", templates: ["studentCode"] }], templates: [{ id: "studentCode", title: "Run", summary: "" }] },
      { id: "blender", name: "Blender", licence: "GPL-3.0", homepage: "https://www.blender.org", summary: "", adds: "3D models.", installed: false, version: "", missing: ["blender"], install: { mac: "brew install --cask blender", linux: "sudo snap install blender --classic", notes: "About 1 GB." }, cost: "medium", sandbox: "preferred", subjects: [], outputs: [], actions: [{ id: "model", summary: "", templates: ["molecule"] }], templates: [{ id: "molecule", title: "Molecule", summary: "" }] },
    ],
  };

  it("lists ready and missing tools with install commands and the sandbox notice", () => {
    const d = doc(renderToString(<ToolsPanel initial={catalogue} />));
    expect(d.textContent).toContain("Ready1");
    expect(d.textContent).toContain("Not installed1");
    // it opens on the missing tools, with the command to install by hand
    expect(d.textContent).toMatch(/brew install --cask blender|sudo snap install blender --classic/);
    expect(d.querySelectorAll(".la-tools-card").length).toBe(1);
  });
});
