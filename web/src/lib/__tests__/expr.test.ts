import { describe, expect, it } from "vitest";
import { compile, evaluate, ExprError, fillTemplate, fmt, MAX_EXPR_LENGTH, templateParts, tryCompile } from "../expr";

describe("expr: arithmetic", () => {
  const cases: [string, number][] = [
    ["1 + 2 * 3", 7], ["(1 + 2) * 3", 9], ["10 / 4", 2.5], ["2 ^ 3 ^ 2", 512], ["2 ** 3", 8],
    ["-2 ^ 2", -4], ["(-2) ^ 2", 4], ["2 ^ -1", 0.5], ["--3", 3], ["+4", 4], ["1 - -1", 2],
    ["1e3 + .5", 1000.5], ["2.5e-1", 0.25], ["pi", Math.PI], ["e", Math.E], ["2pi", 2 * Math.PI], ["3(1 + 1)", 6],
    ["sqrt(16) + abs(-3)", 7], ["min(3, 1, 2) + max(4, 9)", 10], ["pow(2, 10)", 1024], ["floor(2.7) + ceil(2.1) + round(2.5)", 8],
    ["exp(0) + ln(e) + log(1)", 2], ["log10(1000) + log2(8)", 6], ["sin(0) + cos(0) + tan(0)", 1],
    ["2 − 1", 1], ["3 × 2 · 2", 12], ["8 ÷ 2", 4],
  ];
  it.each(cases)("%s = %d", (src, want) => expect(evaluate(src)).toBeCloseTo(want, 10));

  it("uses only the declared variables, compiled once and evaluated many times", () => {
    const f = compile("w*x + b", ["w", "x", "b"]);
    expect(f({ w: 2, x: 3, b: 1 })).toBe(7);
    expect(f({ w: -1, x: 3, b: 1 })).toBe(-2);
    expect(f({ w: 2, x: 3 })).toBeNaN(); // missing variable
    expect(f.source).toBe("w*x + b");
    expect(compile("g^x", ["g", "x"])({ g: 0.9, x: 10 })).toBeCloseTo(0.3486784401, 9);
  });

  it("returns NaN on domain errors and IEEE infinities on division by zero", () => {
    expect(evaluate("sqrt(-1)")).toBeNaN();
    expect(evaluate("ln(-2)")).toBeNaN();
    expect(evaluate("1/0")).toBe(Infinity);
    expect(compile("1/(1-g)", ["g"])({ g: 1 })).toBe(Infinity);
  });
});

describe("expr: safety", () => {
  const bad = [
    "constructor", "alert(1)", "x.constructor", "Math.PI", "this", "window", "globalThis", "process.exit()",
    "a[0]", "'1'", '"x"', "`x`", "x => x", "x = 1", "1; 2", "__proto__", "eval(1)", "Function('return 1')()",
    "toString()", "valueOf", "hasOwnProperty", "sin", "sin()", "pow(1)", "max()", "1 +", "(1", "1)", "", "1 2",
  ];
  it.each(bad)("rejects %j", (src) => {
    expect(() => compile(src, ["x"])).toThrow(ExprError);
    expect(tryCompile(src, ["x"])).toBeNull();
    expect(evaluate(src)).toBeNaN();
  });

  it("does not resolve names from Object.prototype even when declared", () => {
    const f = compile("constructor + 1", ["constructor"]);
    expect(f({})).toBeNaN();
    expect(f({ constructor: 1 } as unknown as Record<string, number>)).toBe(2);
  });

  it("caps length and nesting", () => {
    expect(() => compile("1+".repeat(MAX_EXPR_LENGTH) + "1")).toThrow(/too long/);
    expect(() => compile("(".repeat(120) + "1" + ")".repeat(120))).toThrow(ExprError);
    expect(() => compile("-".repeat(120) + "1")).toThrow(ExprError);
  });

  it("never returns a non-number", () => {
    const f = compile("x", ["x"]);
    expect(typeof f({ x: "5" as unknown as number })).toBe("number");
    expect(f({ x: "5" as unknown as number })).toBe(5);
    expect(f({ x: {} as unknown as number })).toBeNaN();
  });
});

describe("readout templates", () => {
  it("evaluates {expressions} with the slider values", () => {
    const tpl = "A reward 10 steps later counts {g^10} of its value. The sum is bounded by {1/(1-g)} × R_max.";
    expect(fillTemplate(tpl, { g: 0.9 })).toBe("A reward 10 steps later counts 0.349 of its value. The sum is bounded by 10 × R_max.");
    expect(fillTemplate(tpl, { g: 1 })).toContain("bounded by ∞");
    expect(fillTemplate("ŷ(3) = {w*3+b}", { w: 2, b: -1 })).toBe("ŷ(3) = 5");
  });
  it("keeps text it cannot evaluate, and never runs code", () => {
    const parts = templateParts("x {alert(1)} y {constructor} z {1+1}", {});
    expect(parts.map((p) => ("text" in p ? p.text : `[${p.value}]`)).join("")).toBe("x {alert(1)} y {constructor} z [2]");
  });
  it("formats numbers like the Study Hub (real minus sign, trimmed)", () => {
    expect(fmt(-0.5)).toBe("−0.5");
    expect(fmt(2.0)).toBe("2");
    expect(fmt(1 / 3, 2)).toBe("0.33");
    expect(fmt(1e-12)).toBe("0");
    expect(fmt(NaN)).toBe("undefined");
    expect(fmt(-Infinity)).toBe("−∞");
  });
});
