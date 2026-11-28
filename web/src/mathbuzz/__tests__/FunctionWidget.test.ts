import { describe, expect, it } from "vitest";
import { toTex } from "../FunctionWidget";

describe("toTex", () => {
  it("converts vertex form with a braced exponent", () => {
    expect(toTex("a*(x - h)**2 + k")).toBe("a\\,(x - h)^{2} + k");
  });
  it("drops the multiplication sign between linear factors", () => {
    expect(toTex("m*x + c")).toBe("m\\,x + c");
  });
  it("braces a symbolic exponent", () => {
    expect(toTex("a*b**x")).toBe("a\\,b^{x}");
  });
});
