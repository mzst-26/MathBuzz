//display side clean up of generated code: escaped newlines and many statements on one line
import { describe, expect, it } from "vitest";
import { displayCode, remapLines, splitStatements, unescapeFlat } from "../codeformat";

const userMatlab = "num_states = 5; num_actions = 3; discount_factor = 0.9; P = rand(num_states, num_actions, num_states); P = P ./ sum(P, 3); R = rand(num_states, num_actions); V = zeros(num_states, 1); for it = 1:100, V_new = max(R + discount_factor * squeeze(sum(P .* reshape(V, 1, 1, []), 3)), [], 2); V = V_new; end";

describe("unescapeFlat", () => {
  it("turns literal backslash n into line breaks when the code has none", () => {
    const out = unescapeFlat("% Gradient descent\\nx = 0;\\nfor k = 1:100\\n    x = x - 0.1;\\nend", "matlab");
    expect(out.split("\n")).toEqual(["% Gradient descent", "x = 0;", "for k = 1:100", "    x = x - 0.1;", "end"]);
  });
  it("turns literal tabs into tabs", () => {
    expect(unescapeFlat("def f():\\n\\treturn 1", "python")).toBe("def f():\n\treturn 1");
  });
  it("leaves escapes inside string literals alone", () => {
    expect(unescapeFlat('x = 1\\nprint("a\\nb")', "python")).toBe('x = 1\nprint("a\\nb")');
  });
  it("leaves code with real line breaks alone", () => {
    const src = 'print("a\\nb")\nx = 1';
    expect(unescapeFlat(src, "python")).toBe(src);
  });
  it("keeps an apostrophe in a matlab comment from hiding the rest", () => {
    expect(unescapeFlat("% don't panic\\nx = 1;", "matlab")).toBe("% don't panic\nx = 1;");
  });
});

describe("splitStatements", () => {
  it("puts each top level matlab statement on its own line and keeps the semicolons", () => {
    const lines = splitStatements(userMatlab, "matlab");
    expect(lines[0]).toBe("num_states = 5;");
    expect(lines[1]).toBe("num_actions = 3;");
    expect(lines[2]).toBe("discount_factor = 0.9;");
    expect(lines[3]).toBe("P = rand(num_states, num_actions, num_states);");
    expect(lines).toContain("for it = 1:100");
    expect(lines).toContain("    V = V_new;");
    expect(lines[lines.length - 1]).toBe("end");
    for (const l of lines) {
      expect(l.length).toBeLessThan(100);
    }
  });
  it("does not split inside brackets or strings", () => {
    const line = "A = [1 2; 3 4]; s = 'a; b'; disp(s); x = 1; y = 2; z = 3; w = 4; q = 5; r = 6; t = 7; u = 8";
    const lines = splitStatements(line, "matlab");
    expect(lines[0]).toBe("A = [1 2; 3 4];");
    expect(lines[1]).toBe("s = 'a; b';");
  });
  it("drops python semicolons and keeps a compound statement whole", () => {
    expect(splitStatements("import numpy as np; x = np.zeros(10); y = x + 1; z = y * 2; print(x, y, z, 'done; really')", "python"))
      .toEqual(["import numpy as np", "x = np.zeros(10)", "y = x + 1", "z = y * 2", "print(x, y, z, 'done; really')"]);
    const compound = "for i in range(10): total = total + i; count = count + 1; print(total, count, 'still the loop body')";
    expect(splitStatements(compound, "python")).toEqual([compound]);
  });
  it("leaves for loop headers in javascript alone", () => {
    const line = "for (let i = 0; i < n; i++) { total += values[i] * weights[i]; } console.log(total); return total;";
    const lines = splitStatements(line, "javascript");
    expect(lines[0].startsWith("for (let i = 0; i < n; i++)")).toBe(true);
  });
  it("leaves short lines and other languages alone", () => {
    expect(splitStatements("x = 1; y = 2", "matlab")).toEqual(["x = 1; y = 2"]);
    expect(splitStatements("SELECT a FROM b; SELECT c FROM d; SELECT e FROM f; SELECT g FROM h; SELECT i FROM j", "sql")).toHaveLength(1);
  });
});

describe("displayCode and remapLines", () => {
  it("splits the user matlab line and keeps stage lines that were written for the split code", () => {
    const d = displayCode(userMatlab, "matlab");
    expect(d.code.split("\n").length).toBeGreaterThanOrEqual(10);
    expect(remapLines([1, 2, 3], d)).toEqual([1, 2, 3]);
  });
  it("maps a highlight on an original line to every line it became", () => {
    const src = "a = 1;\nb = 2; c = 3; d = 4; e = 5; f = 6; g = 7; h = 8; i = 9; j = 10; k = 11; l = 12; m = 13;\nz = 0;";
    const d = displayCode(src, "matlab");
    const lines = d.code.split("\n");
    expect(lines[0]).toBe("a = 1;");
    expect(lines[lines.length - 1]).toBe("z = 0;");
    expect(remapLines([3], d)).toEqual([lines.length]);
    expect(remapLines([2], d)).toEqual(Array.from({ length: lines.length - 2 }, (_, i) => i + 2));
  });
  it("unescapes and keeps stage numbers that refer to the unescaped lines", () => {
    const d = displayCode("% Gradient descent\\nx = 0;\\nfor k = 1:100\\n    x = x - 0.1 * (2 * (x - 3));\\nend\\ndisp(x)", "matlab");
    expect(d.code.split("\n")).toHaveLength(6);
    expect(remapLines([4], d)).toEqual([4]);
  });
  it("returns ordinary code unchanged", () => {
    const src = "def f(x):\n    return x + 1\n";
    const d = displayCode(src, "python");
    expect(d.code).toBe(src);
    expect(d.changed).toBe(false);
  });
});
