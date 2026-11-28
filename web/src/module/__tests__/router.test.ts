import { describe, expect, it } from "vitest";
import { parseRoute, paths } from "../router";

describe("parseRoute", () => {
  it("parses every module route", () => {
    expect(parseRoute("/")).toEqual({ name: "home" });
    expect(parseRoute("/modules")).toEqual({ name: "redirect", to: "/" });
    expect(parseRoute("/learn/fractions")).toEqual({ name: "learn", skillId: "fractions", test: false });
    expect(parseRoute("/learn/fractions/test")).toEqual({ name: "learn", skillId: "fractions", test: true });
    expect(parseRoute("/diagnostic")).toEqual({ name: "diagnostic" });
    expect(parseRoute("/path")).toEqual({ name: "mbpath" });
    expect(paths.diagnostic("a b")).toBe("/diagnostic?goal=a%20b");
    expect(parseRoute("/m/m-rl")).toEqual({ name: "dashboard", id: "m-rl" });
    expect(parseRoute("/m/m-rl/")).toEqual({ name: "dashboard", id: "m-rl" });
    expect(parseRoute("/m/m-rl/u/u-rl")).toEqual({ name: "unit", id: "m-rl", unitId: "u-rl" });
    expect(parseRoute("/m/m-rl/map")).toEqual({ name: "map", id: "m-rl" });
    expect(parseRoute("/m/m-rl/learning")).toEqual({ name: "learning", id: "m-rl" });
    expect(parseRoute("/m/m-rl/g/g-task3")).toEqual({ name: "goal", id: "m-rl", goalId: "g-task3" });
    expect(parseRoute("/m/m-rl/materials")).toEqual({ name: "materials", id: "m-rl" });
  });
  it("redirects old space URLs", () => {
    expect(parseRoute("/s/abc")).toEqual({ name: "redirect", to: "/m/abc" });
  });
  it("decodes segments and rejects unknown paths", () => {
    expect(parseRoute("/m/a%20b/u/c%2Fd")).toEqual({ name: "unit", id: "a b", unitId: "c/d" });
    expect(parseRoute("/m/x/nope").name).toBe("notfound");
    expect(parseRoute("/m").name).toBe("notfound");
    expect(parseRoute("/other").name).toBe("notfound");
    expect(parseRoute("/m/x/u").name).toBe("notfound");
  });
  it("round-trips built paths", () => {
    expect(parseRoute(paths.unit("a b", "u/1"))).toEqual({ name: "unit", id: "a b", unitId: "u/1" });
    expect(paths.unit("m", "u", "sec")).toBe("/m/m/u/u#sec");
    expect(parseRoute(paths.goal("m", "g"))).toEqual({ name: "goal", id: "m", goalId: "g" });
  });
});
