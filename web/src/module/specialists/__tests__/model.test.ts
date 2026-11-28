import { describe, expect, it } from "vitest";
import { describe as sentence, forUnit, groupByUnit, summaryText, type SpecEvent } from "../model";

const ev = (o: Partial<SpecEvent> & Pick<SpecEvent, "at" | "specialist" | "role" | "target">): SpecEvent =>
  ({ model: "m", ms: 1200, outcome: "ok", ...o });
const events: SpecEvent[] = [
  ev({ at: 3, specialist: "Linear algebra", role: "section", target: { id: "s2", title: "Eigenvectors", unit: { id: "u2", title: "Matrices" } }, outcome: "fallback", model: "qwen3:1.7b", note: "validation failed" }),
  ev({ at: 1, specialist: "Calculus", role: "outline", target: { id: "u1", title: "Limits" } }),
  ev({ at: 2, specialist: "Linear algebra", role: "section", ms: 3400, target: { id: "s1", title: "Matrices as maps", unit: { id: "u2", title: "Matrices" } } }),
];

describe("specialists model", () => {
  it("groups by unit, oldest first, section events join their unit", () => {
    const g = groupByUnit(events);
    expect(g.map((x) => [x.unitId, x.events.length])).toEqual([["u1", 1], ["u2", 2]]);
    expect(g[1].events[0].target.id).toBe("s1");
  });
  it("filters to one unit", () => {
    expect(forUnit(events, "u2")).toHaveLength(2);
    expect(forUnit(events, "u1")).toHaveLength(1);
  });
  it("writes the timeline sentences", () => {
    const g = groupByUnit(events);
    expect(sentence(g[0].events[0])).toBe("Calculus specialist wrote the outline (1.2 s)");
    expect(sentence(g[1].events[0])).toBe("Linear algebra specialist wrote section 'Matrices as maps' (3.4 s)");
    expect(sentence(g[1].events[1])).toBe("fallback to qwen3:1.7b for 'Eigenvectors' (validation failed)");
  });
  it("collapsed summary", () => {
    const s = ["Linear algebra", "Calculus", "Statistics"].map((name, i) => ({ id: `${i}`, name, model: "m", installed: true }));
    expect(summaryText(s)).toBe("Built by 3 maths specialists · Linear algebra · Calculus · Statistics");
    expect(summaryText(s.slice(0, 1))).toBe("Built by 1 maths specialist · Linear algebra");
  });
});
