import { beforeEach, describe, expect, it } from "vitest";
import type { ModuleCard, StreamEvent } from "../../lib/api";
import type { Graph, LearningView, Module, UnitDetail } from "../../lib/module";
import moduleRl from "../../fixtures/module-rl.json";
import { mockDocsApi, mockModuleApi, resetMock } from "../mock";

const keys = (o: object) => Object.keys(o).sort();
const CARD_KEYS: (keyof ModuleCard)[] = ["id", "title", "subtitle", "lead", "status", "units_total", "units_studied", "concepts_total", "concepts_mastered", "next_deadline", "updated_at"];

beforeEach(() => resetMock());

describe("mock module API matches the contract", () => {
  it("list returns ModuleCards", async () => {
    const l = await mockModuleApi.list();
    expect(l).toHaveLength(1);
    expect(keys(l[0])).toEqual([...CARD_KEYS].sort());
    expect(l[0].units_total).toBe(5);
  });
  it("get returns a Module with the fixture's fields and advances the build", async () => {
    const m: Module = await mockModuleApi.get("m-rl");
    expect(keys(m)).toEqual(keys(moduleRl));
    const q1 = m.units.find((u) => u.id === "u-q")!.progress;
    const m2 = await mockModuleApi.get("m-rl");
    expect(m2.units.find((u) => u.id === "u-q")!.progress).toBeGreaterThan(q1);
    expect(m2.build?.message).toMatch(/Writing section \d+ of \d+|Planning the course structure/);
  });
  it("graph, learning and unit have contract shapes", async () => {
    const g: Graph = await mockModuleApi.graph("m-rl");
    expect(keys(g)).toEqual(["concepts", "documents", "edges", "goals", "units"]);
    const L: LearningView = await mockModuleApi.learning("m-rl");
    expect(keys(L)).toEqual(["coach", "due", "explanations", "mastery_by_unit", "next", "not_started", "stats", "struggles"]);
    const u: UnitDetail = await mockModuleApi.unit("u-rl");
    expect(u.status).toBe("ready");
    expect(u.page?.sections.length).toBeGreaterThan(3);
    expect(u.step_ratings).toBeTypeOf("object");
    const planned = await mockModuleApi.unit("u-deep");
    expect(["planned", "outlined"]).toContain(planned.status);
    expect(planned.page?.sections.some((s) => s.status === "planned")).toBe(true);  // structure first: the outline is there
  });
  it("create builds a new module that plans then writes units", async () => {
    const { id } = await mockModuleApi.create("Teach me linear algebra", [], { code_language: "python" });
    let m = await mockModuleApi.get(id);
    for (let i = 0; i < 4; i++) m = await mockModuleApi.get(id);
    expect(m.units.length).toBeGreaterThan(0);
    expect(m.units.some((u) => u.status === "outlined" || u.status === "ready")).toBe(true);
    expect(m.units.every((u) => u.status === "planned" || (u.sections_total ?? 0) > 0)).toBe(true);
  });
  it("streams the tutor and the creator", async () => {
    const ev: StreamEvent[] = [];
    await mockModuleApi.ask("m-rl", "why?", null, "Step 1", (e) => ev.push(e));
    expect(ev.some((e) => e.type === "token")).toBe(true);
    expect(ev.some((e) => e.type === "sources")).toBe(true);
    expect(ev.at(-1)?.type).toBe("end");
    const cr: { type: string }[] = [];
    await mockModuleApi.creator("m-rl", "Add a unit on policy gradients", (e) => cr.push(e));
    expect(cr.some((e) => e.type === "action")).toBe(true);
    const m = await mockModuleApi.get("m-rl");
    expect(m.units.some((u) => /policy gradients/i.test(u.title))).toBe(true);
  }, 20000);
  it("serves documents", async () => {
    const d = await mockDocsApi.documents("m-rl");
    expect(d.map((x) => x.id)).toEqual(["d-l7", "d-l8"]);
    expect((await mockDocsApi.system()).fake).toBe(true);
  });
});
