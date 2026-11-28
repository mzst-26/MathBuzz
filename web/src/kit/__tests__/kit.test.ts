/* The scene kit (ported from the Study Hub): the essence of tools/forge/recipes_check.mjs, speech parity with the
   Python twin, the backend export, and model text never becoming markup. */
import { describe, expect, it } from "vitest";
import { RECIPES, KINDS, fillRecipe, compile, speakable, speakIssues, worstCase, recipeSchema, prepareSync } from "../index";
import * as D from "../diagram.js";
import { enrichSpec, findArt, texBox, texSizeIssue } from "../art.js";
import { RECIPE, recipeCard } from "../recipes.js";
import texCases from "../tex-cases.json";
// @ts-expect-error - plain Node test helper, no types
import { readText } from "../../../scripts/read-text.mjs";
import { importSvg } from "../sanitize";
import cases from "../speak-cases.json";
import flat from "../assets/art-flat.json";
import d3 from "../assets/art-3d.json";
import type { DiagramSpec } from "../types";
// @ts-expect-error - plain Node build script, no types
import { stale } from "../../../scripts/export-recipes.mjs";

const LIB = { flat: (flat as { art: Record<string, unknown> }).art, "3d": (d3 as { art: Record<string, unknown> }).art };
const layout = (spec: DiagramSpec) => { const sp = JSON.parse(JSON.stringify(spec)); const iss = enrichSpec(sp, LIB); return iss.concat(D.compile(sp).issues); };
type Ex = { id: string; recipe: string; slots: unknown };
const EXAMPLES: Ex[] = Object.values(import.meta.glob("../examples/examples/*.json", { eager: true, import: "default" }) as Record<string, { examples: Ex[] }>).flatMap((f) => f.examples);

describe("kit API", () => {
  it("has the 15 diagram kinds and the 38 recipes", () => {
    expect(KINDS).toEqual(["canvas", "plot", "heatmap", "network", "space3d", "flow", "table", "compare", "grid", "timeline", "bars", "scatter", "calc", "tree", "equation"]);
    expect(RECIPES.length).toBe(38);
    for (const r of RECIPES) {
      expect(r.id && r.family && r.use && r.moves.length && r.order.length).toBeTruthy();
      expect(recipeSchema(r.id)).toMatchObject({ type: "object", additionalProperties: false });
    }
  });
  it("compile() works on a spec without changing it", () => {
    const { spec } = fillRecipe("cycle", worstCase("cycle", "min"));
    const before = JSON.stringify(spec);
    const c = compile(spec!);
    expect(c.kind).toBe("canvas");
    expect(c.issues).toEqual([]);
    expect(JSON.stringify(spec)).toBe(before);
  });
});

describe("recipes_check (ported)", () => {
  it("every recipe filled with its longest and shortest text lays out with no problems", { timeout: 60000 }, () => {
    for (const r of RECIPES) for (const mode of ["max", "min"] as const) {
      const out = fillRecipe(r.id, worstCase(r.id, mode));
      const iss = out.issues.concat(out.spec ? layout(out.spec) : ["no spec"]);
      expect(iss, `${r.id} (${mode})`).toEqual([]);
    }
  });
  it("every example in the bank fills and lays out with no problems", { timeout: 60000 }, () => {
    expect(EXAMPLES.length).toBe(452);
    const seen = new Set<string>();
    for (const e of EXAMPLES) {
      const out = fillRecipe(e.recipe, e.slots);
      seen.add(e.recipe);
      expect(out.issues.concat(out.spec ? layout(out.spec) : ["no spec"]), e.id).toEqual([]);
      expect(out.says.length, e.id).toBeGreaterThan(0);
    }
    expect(seen.size).toBe(38);
  });
  it("reports slot problems for the model to repair", () => {
    const out = fillRecipe("nudge-update", { thing: "x", old: "abc", target: "3", rate: "2", rate_name: "a", formula: "Q", say_old: "Q(a) is 3", say_target: "It arrives now.", say_gap: "The gap is {gap} here.", say_new: "Move {foo} now please.", say_rule: "Read the rule aloud." });
    expect(out.issues.join(" | ")).toMatch(/old must be a plain number/);
    expect(out.issues.join(" | ")).toMatch(/rate must be between 0 and 1/);
    expect(out.issues.join(" | ")).toMatch(/\{foo\} is not a placeholder/);
    expect(fillRecipe("nope", {}).spec).toBeNull();
  });
});

describe("speech (shared cases with backend/learnanything/orchestrator/speak.py)", () => {
  it("matches every stored case", () => {
    for (const c of (cases as { cases: { in: string; speakable: string; issues: string[] }[] }).cases) {
      expect(speakable(c.in), c.in).toBe(c.speakable);
      expect(speakIssues(c.in, "line"), c.in).toEqual(c.issues);
    }
  });
});

describe("export for the backend", () => {
  it("backend/learnanything/data/*.json is up to date (run: node web/scripts/export-recipes.mjs)", () => {
    expect(stale()).toEqual([]);
  });
});

describe("pictures and formulas", () => {
  it("finds pictures by everyday names", () => {
    expect(findArt("light bulb").name).toBe("light-bulb");
    expect(findArt("zzqqxx").miss).toBe(true);
  });
  it("refuses dangerous TeX and estimates formula boxes", () => {
    expect("error" in texBox("\\href{javascript:alert(1)}{x}")).toBe(true);
    expect("error" in texBox("\\frac{1}{")).toBe(true);
    const b = texBox("Q(s,a) \\leftarrow Q(s,a) + \\alpha (r - Q(s,a))");
    expect("w" in b && b.w > 100).toBe(true);
  });
});

/* every string slot gets a hostile value: it must come out as text, never as markup */
const NASTY = ['<script>alert(1)</script>', '<img src=x onerror=alert(1)>', 'javascript:alert(1)', '</svg><b>x</b>', '"><svg onload=alert(1)>', "'; } x { "];
function hostile(slots: Record<string, unknown>, n: number): Record<string, unknown> {
  const walk = (v: unknown, k = ""): unknown => {
    if (Array.isArray(v)) return v.map((x) => walk(x));
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([kk, x]) => [kk, walk(x, kk)]));
    if (typeof v === "string" && !/^-?\d+(\.\d+)?$/.test(v)) return NASTY[(n + k.length) % NASTY.length];
    return v;
  };
  return walk(slots) as Record<string, unknown>;
}
describe("model text never becomes markup (XSS)", () => {
  it("every recipe with hostile strings in every slot renders as text", () => {
    for (const r of RECIPES) for (let n = 0; n < NASTY.length; n++) {
      const out = fillRecipe(r.id, hostile(worstCase(r.id, "max") as Record<string, unknown>, n));
      if (!out.spec) continue;
      const { spec } = prepareSync(out.spec, LIB);
      const c = D.compile(spec);
      for (const palette of ["css", "light"] as const) {
        const markup = D.svg(c, { beat: null, palette, title: NASTY[n] });
        const el = importSvg(markup);
        expect(el, `${r.id} ${n} parses`).not.toBeNull();
        const all = [el!, ...el!.querySelectorAll("*")];
        for (const e of all) {
          expect(["script", "img", "iframe", "object", "embed", "a", "style"]).not.toContain(e.localName);
          if (e.localName === "foreignObject") expect(e.childNodes.length).toBe(0);
          for (const a of e.attributes) {
            expect(a.name.startsWith("on"), `${r.id}: attribute ${a.name}`).toBe(false);
            expect(/javascript:/i.test(a.value), `${r.id}: ${a.name}=${a.value}`).toBe(false);
            if (a.name === "href") expect(a.value.startsWith("#")).toBe(true);
          }
        }
        // the raw markup itself never carries an unescaped tag from the model
        expect(markup).not.toMatch(/<(script|img|b)\b/);
      }
    }
  }, 120000);
  it("the sanitiser drops anything outside the allow-list", () => {
    const el = importSvg('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><a href="javascript:x"><text>t</text></a><rect onclick="x" style="fill:url(http://e/x);stroke:var(--ink)" width="1"/><use href="http://e/x#y"/><foreignObject><div xmlns="http://www.w3.org/1999/xhtml">x</div></foreignObject></svg>');
    expect(el).not.toBeNull();
    const html = el!.outerHTML;
    expect(html).not.toMatch(/script|onclick|javascript|http:|<a|<div/);
    expect(el!.querySelector("rect")!.getAttribute("style")).toBe("stroke:var(--ink)");
    expect(importSvg("<not svg")).toBeNull();
  });
});

describe("audit regressions", () => {
  it("I3: formula rules match the shared cases (the server asserts the same file)", () => {
    for (const c of texCases.cases) expect([c.tex, !("error" in texBox(c.tex))]).toEqual([c.tex, c.ok]);
    expect(texSizeIssue("a \\kern-2em b")).toMatch(/negative/);
    expect(texSizeIssue("\\rule{1em}{30em}")).toMatch(/too large/);
  });
  it("I3: a refused formula is drawn as a neutral placeholder, never as raw TeX", () => {
    const { spec } = fillRecipe("black-box", { ...worstCase("black-box", "min"), formula: "x \\kern-30em = y", say_formula: "Read it." });
    const sp = JSON.parse(JSON.stringify(spec));
    const issues = enrichSpec(sp, null);
    expect(issues.join(" ")).toMatch(/negative/);
    const c = D.compile(sp);
    const svg = D.svg(c, { palette: "css" });
    expect(svg).not.toContain("kern");
    expect(svg).toContain("(formula not shown)");
  });
  it("M5: prototype names are unknown recipes, icons, tones and formulas (no throw)", () => {
    for (const id of ["__proto__", "constructor", "toString", "hasOwnProperty"]) {
      expect(RECIPE[id]).toBeUndefined();
      expect(fillRecipe(id, {}).issues[0]).toMatch(/unknown recipe/);
      expect(recipeSchema(id)).toBeNull();
      expect(recipeCard(id)).toBe("");
      expect(worstCase(id)).toBeNull();
    }
    const spec = { kind: "canvas", elements: [
      { id: "a", type: "box", at: [0, 0], w: 2, h: 1, label: "A", icon: "constructor", tone: "__proto__" },
      { id: "b", type: "icon", at: [3, 0], w: 2, h: 1, label: "B", icon: "toString", tone: "constructor" },
      { id: "c", type: "formula", at: [0, 2], w: 4, h: 2, tex: "constructor" },
      { id: "d", type: "formula", at: [4, 2], w: 4, h: 2, tex: "__proto__" }],
      arrows: [{ id: "x", from: "a", to: "b", tone: "toString" }], beats: [{ say: "One.", show: ["a", "b", "c", "d", "x"], hl: [] }] } as unknown as DiagramSpec;
    const sp = JSON.parse(JSON.stringify(spec));
    expect(() => { enrichSpec(sp, LIB); const c = D.compile(sp); D.svg(c, { palette: "css" }); }).not.toThrow();
    expect(Object.getPrototypeOf(sp._tex)).toBeNull();
  });
  it("M8: side-column scenes scale to fit; the sideways-scroll minimum only applies on a phone-narrow viewport", () => {
    const css = (readText("src/unit/scene.css") as string).replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css).not.toMatch(/@container[^{]*\{[^}]*min-width:\s*560px/);
    const m = /@media\s*\(max-width:\s*(\d+)px\)\s*\{([^}]*)\}/.exec(css);
    expect(m && Number(m[1])).toBeLessThanOrEqual(520);
    expect(m![2]).toMatch(/:not\(\.big\)[^{]*dg-svg/);
    expect(m![2]).toContain("min-width:560px");
    expect(css).toMatch(/\.vscene \.scene-view \.dg-svg,\.vscene \.scene-view \.dg3-holder\{max-width:100%\}/);
  });
});

describe("real-model findings (21 Nov)", () => {
  it("calc lines show × and ÷ for * and /, and still evaluate the expression as written", () => {
    expect(D.showOps("0.1 * 10")).toBe("0.1 × 10");
    expect(D.showOps("30/100")).toBe("30 ÷ 100");
    expect(D.showOps("0.9 × 10")).toBe("0.9 × 10");
    const f = fillRecipe("worked-calc", { lines: [
      { left: "Later reward", expr: "0.1 * 10", say: "A reward of ten one step later is worth {r1}." },
      { left: "Total", expr: "10 + 0.1*10", say: "Together that makes {r2}." }], say_end: "Later rewards count for less." });
    expect(f.values?.r1).toBe(1);
    expect(f.values?.r2).toBe(11);
    const markup = D.svg(compile(f.spec!), { beat: null });
    expect(markup).toContain("0.1 × 10");
    expect(markup).toContain("10 + 0.1 × 10");
    expect(markup).not.toContain("0.1 * 10");
    expect(f.says.map((s) => s.text).join(" ")).toContain("worth 1.");
  });
});
