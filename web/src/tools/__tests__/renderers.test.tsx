// Browser tool renderers: pure builders, every gallery spec mounts (libraries mocked, jsdom has no WebGL or layout),
// and text from a spec is only ever shown as text.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import specs from "../__fixtures__/browserSpecs.json";
import { keyAccidentals, melodyScore, numeralChord, parsePitch, pitchName, scaleScore, scoreFor, intervalItems } from "../renderers/abcMusic";
import { BrowserArtifact } from "../renderers/BrowserArtifact";
import { boardSkeleton, wrap } from "../renderers/excalidrawScene";
import { integral, normalProbability, orthocentre, riemann } from "../renderers/jsxMath";
import { binColour, focusBounds, makeBins, readCountries } from "../renderers/leafletData";
import { hasRenderer, rendererLoaders } from "../renderers/loaders";
import { mermaidSource } from "../renderers/mermaidSource";
import type { BrowserDoc } from "../renderers/types";
import countries from "../renderers/data/countries110m.json";

const docs = specs as BrowserDoc[];
(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const EVIL = `x"]; click a call alert(1) <img src=x onerror=alert(1)> {{t}} #quot; \`$x\``;

const mermaidCalls: string[] = [];
vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(async (_id: string, src: string) => {
      mermaidCalls.push(src);
      return { svg: `<svg xmlns="http://www.w3.org/2000/svg"><text>ok</text><script>window.hacked=1</script><foreignObject><img src=x onerror="window.hacked=1"></foreignObject></svg>` };
    }),
  },
}));
const abcCalls: string[] = [];
vi.mock("abcjs", () => ({ default: { renderAbc: (_el: unknown, abc: string) => abcCalls.push(abc) } }));
const viewerCalls: string[] = [];
vi.mock("3dmol", () => ({
  setSyncSurface: vi.fn(),
  SurfaceType: { VDW: 1 },
  createViewer: () => ({
    addModel: (data: string, format: string) => {
      viewerCalls.push(format + ":" + data.length);
      return { selectedAtoms: () => [{ elem: "C", index: 0, x: 0, y: 0, z: 0 }] };
    },
    setStyle: vi.fn(), addStyle: vi.fn(), addLabel: vi.fn(), addSurface: vi.fn(), zoomTo: vi.fn(), zoom: vi.fn(),
    spin: vi.fn(), render: vi.fn(), resize: vi.fn(), clear: vi.fn(),
  }),
}));
vi.mock("leaflet", () => ({ default: { map: () => { throw new Error("no layout in jsdom"); } } }));
vi.mock("leaflet/dist/leaflet.css", () => ({}));
const created: string[] = [];
// a JSXGraph element stand in: numbers for coordinates and values, any method is a no-op
function element(): Record<string, unknown> {
  return new Proxy({}, { get: (target: Record<string, unknown>, key: string) => {
    if (key in target) return target[key];
    if (key === "X" || key === "Y") return () => 1;
    if (key === "Value") return () => 2;
    if (key === "then") return undefined;
    return () => undefined;
  }, set: (target: Record<string, unknown>, key: string, value: unknown) => { target[key] = value; return true; } });
}
vi.mock("jsxgraph", () => ({
  default: {
    Options: { jc: { compile: true } },
    JSXGraph: {
      initBoard: () => ({ create: (kind: string) => { created.push(kind); return element(); }, suspendUpdate() {}, unsuspendUpdate() {}, on() {} }),
      freeBoard: () => undefined,
    },
  },
}));
vi.mock("@excalidraw/excalidraw", () => ({
  Excalidraw: () => <div data-testid="excalidraw" />,
  convertToExcalidrawElements: (s: unknown[]) => s,
}));
vi.mock("@excalidraw/excalidraw/index.css", () => ({}));

let host: HTMLDivElement | null = null;
afterEach(() => {
  host?.remove();
  host = null;
});

async function mount(node: React.ReactNode): Promise<HTMLDivElement> {
  host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(node);
  });
  for (let i = 0; i < 5; i++) {
    await act(async () => {
      await new Promise((r) => setTimeout(r, 0));
    });
  }
  return host;
}

describe("gallery fixture", () => {
  it("has every template of the six tools and a renderer for each", () => {
    const count: Record<string, number> = {};
    for (const d of docs) {
      count[d.renderer] = (count[d.renderer] ?? 0) + 1;
      expect(hasRenderer(d.renderer)).toBe(true);
    }
    expect(count).toEqual({ mermaid: 12, abcjs: 12, mol3d: 11, leaflet: 10, jsxgraph: 10, excalidraw: 10 });
    expect(Object.keys(rendererLoaders).sort()).toEqual(["abcjs", "excalidraw", "jsxgraph", "leaflet", "mermaid", "mol3d"]);
  });
});

describe("mermaid source", () => {
  it("builds a diagram for every mermaid template", () => {
    for (const d of docs.filter((x) => x.renderer === "mermaid")) {
      const src = mermaidSource(d.spec);
      expect(src.length, d.template).toBeGreaterThan(10);
      expect(src).not.toMatch(/<[a-z]|[`$]/);
    }
  });

  it("keeps hostile labels inside their quotes", () => {
    const src = mermaidSource({ kind: "flowchart", nodes: [{ id: "a", label: EVIL, kind: "step" }, { id: "end", label: "b" }],
      links: [{ from: "a", to: "end", label: EVIL }] });
    const lines = src.split("\n");
    expect(lines).toHaveLength(4);
    expect(lines[1]).toMatch(/^ {2}n_a\["[^"]*"\]$/);
    expect(src).not.toMatch(/<img|[#$`]/);
    expect(src).toContain("n_end");
  });
});

describe("music", () => {
  it("spells pitches, scales and chords", () => {
    expect(pitchName(parsePitch("F#4")!)).toBe("F#4");
    const dMinor = scaleScore({ kind: "scale", tonic: "D", mode: "harmonicMinor", octaves: 1, direction: "up", clef: "treble", showSteps: true });
    expect(dMinor.events.map((e) => e.midi[0])).toEqual([62, 64, 65, 67, 69, 70, 73, 74]);
    expect(dMinor.abc).toContain('"_3S"^c');
    const e7 = numeralChord(parsePitch("A4")!, true, "V7").map(pitchName);
    expect(e7).toEqual(["E5", "G#5", "B5", "D6"]);
    expect(numeralChord(parsePitch("C4")!, false, "vii°").map(pitchName)).toEqual(["B4", "D5", "F5"]);
    expect(keyAccidentals("Eb")).toEqual([0, 0, -1, 0, 0, -1, -1]);
    expect(intervalItems({ root: "C4", intervals: ["A4", "d5"] }).map((i) => pitchName(i.pitches[1]))).toEqual(["F#4", "Gb4"]);
  });

  it("writes bar lines and key accidentals in melodies", () => {
    const s = melodyScore({ key: "D", time: "3/4", notes: ["F#4/q", "F4/q", "F4/q", "F#4/dh"], tempo: 90 });
    expect(s.abc).toContain("K:D");
    // the natural lasts to the bar line, after it the key signature sharp holds again
    expect(s.abc.split("\n").pop()).toBe("F2 =F2 F2 | F6 |]");
    expect(s.events).toHaveLength(4);
  });

  it("makes a score for every note based abcjs template", () => {
    for (const d of docs.filter((x) => x.renderer === "abcjs" && x.spec.kind !== "keySignatures")) {
      const score = scoreFor(d.spec);
      expect(score, d.template).not.toBeNull();
      expect(score!.abc).toMatch(/K:/);
      expect(score!.events.length).toBeGreaterThan(0);
    }
  });
});

describe("maths and maps", () => {
  it("computes sums, areas, probabilities and centres", () => {
    const sq = (x: number) => x * x;
    expect(riemann(sq, 0, 2, 4, "left")).toBeCloseTo(1.75, 10);
    expect(riemann(sq, 0, 2, 4, "right")).toBeCloseTo(3.75, 10);
    expect(integral(sq, 0, 2)).toBeCloseTo(8 / 3, 8);
    expect(normalProbability(-1, 1, 0, 1)).toBeCloseTo(0.6827, 4);
    const h = orthocentre([0, 0], [4, 0], [0, 3]);
    expect(h[0]).toBeCloseTo(0, 10);
    expect(h[1]).toBeCloseTo(0, 10);
  });

  it("bins values and frames continents", () => {
    const bins = makeBins([0, 10], false);
    expect(binColour(0, bins)).toBe(bins.colours[0]);
    expect(binColour(10, bins)).toBe(bins.colours[4]);
    const list = readCountries(countries);
    expect(list).toHaveLength(177);
    const [[s, w], [n, e]] = focusBounds(list, "Europe");
    expect(s).toBeGreaterThan(33);
    expect(n).toBeLessThanOrEqual(71.5);
    expect(w).toBeGreaterThanOrEqual(-25);
    expect(e).toBeLessThanOrEqual(45);
  });

  it("lays out every board with arrows from box to box", () => {
    for (const d of docs.filter((x) => x.renderer === "excalidraw")) {
      const els = boardSkeleton(d.spec);
      expect(els.length, d.template).toBeGreaterThan(0);
      for (const el of els.filter((x) => x.type === "arrow" && Array.isArray(x.points))) {
        const pts = el.points as number[][];
        expect(Math.hypot(pts[1][0], pts[1][1])).toBeGreaterThan(0);
      }
    }
    expect(wrap("one two three four", 9)).toBe("one two\nthree\nfour");
  });
});

describe("mounting", () => {
  it("mounts every gallery spec through its lazy renderer", { timeout: 60000 }, async () => {
    for (const d of docs) {
      const el = await mount(<BrowserArtifact doc={d} />);
      expect(el.querySelector(".la-br"), `${d.renderer}.${d.template}`).not.toBeNull();
      const errors = Array.from(el.querySelectorAll(".la-br-error")).map((e) => e.textContent);
      if (d.renderer !== "leaflet") {
        expect(errors, `${d.renderer}.${d.template}`).toEqual([]);
      }
      host?.remove();
    }
    expect(mermaidCalls.length).toBe(12);
    expect(abcCalls.length).toBeGreaterThan(5);
    expect(viewerCalls.some((c) => c.startsWith("pdb:"))).toBe(true);
    expect(created).toContain("curve");
    expect(created).not.toContain("functiongraph");
  });

  it("cleans the svg mermaid returns", async () => {
    const el = await mount(<BrowserArtifact doc={docs.find((d) => d.renderer === "mermaid")!} />);
    expect(el.querySelector("svg text")?.textContent).toBe("ok");
    expect(el.querySelector("script")).toBeNull();
    expect(el.querySelector("img")).toBeNull();
    expect((window as unknown as { hacked?: number }).hacked).toBeUndefined();
  });

  it("shows hostile strings as text only", async () => {
    const compare: BrowserDoc = { renderer: "leaflet", template: "compareCountries", templateVersion: 1, toolVersion: "1",
      spec: { kind: "compare", title: EVIL, metrics: [EVIL], rows: [{ iso3: "KEN", values: [EVIL] }, { iso3: "NOR", values: ["1"] }] } };
    const el = await mount(<BrowserArtifact doc={compare} />);
    expect(el.querySelector("img")).toBeNull();
    expect(el.querySelector(".la-br-title")?.textContent).toBe(EVIL);
    expect(el.querySelector("th:nth-child(2)")?.textContent).toBe(EVIL);
    const board: BrowserDoc = { renderer: "excalidraw", template: "blankBoard", templateVersion: 1, toolVersion: "1",
      spec: { kind: "board", layout: "blank", prompt: "<script>window.hacked=1</script>" } };
    const b = await mount(<BrowserArtifact doc={board} />);
    expect(b.querySelector("script")).toBeNull();
    expect(b.textContent).toContain("<script>window.hacked=1</script>");
  });

  it("refuses an unknown renderer", async () => {
    const el = await mount(<BrowserArtifact doc={{ renderer: "evil", template: "x", templateVersion: 1, toolVersion: "", spec: {} }} />);
    expect(el.textContent).toContain("Unknown figure type evil");
  });
});
