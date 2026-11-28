import { describe, expect, it } from "vitest";
import { highlightHtml, normaliseLang, tokenize, type Token } from "../highlight";

const of = (line: Token[], c: Token["c"]) => line.filter((t) => t.c === c).map((t) => t.v);
const join = (lines: Token[][]) => lines.map((l) => l.map((t) => t.v).join("")).join("\n");

describe("highlight", () => {
  it("round-trips the source exactly", () => {
    const src = "def f(x):\n    # comment\n    return x * 2.5 + 'a'\n\n";
    expect(join(tokenize(src, "python"))).toBe(src);
  });

  it("python: keywords, strings, numbers, comments", () => {
    const [l] = tokenize("if x > 10: print('hi')  # note", "python");
    expect(of(l, "kw")).toEqual(["if"]);
    expect(of(l, "nu")).toEqual(["10"]);
    expect(of(l, "st")).toEqual(["'hi'"]);
    expect(of(l, "cm")).toEqual(["# note"]);
  });

  it("python: # inside a string is not a comment; triple-quoted strings span lines", () => {
    const [a] = tokenize('s = "a # b"', "python");
    expect(of(a, "cm")).toEqual([]);
    const lines = tokenize('doc = """one\ntwo\nthree""" + x', "python");
    expect(of(lines[1], "st")).toEqual(["two"]);
    expect(of(lines[2], "st")).toEqual(['three"""']);
    expect(lines[2].some((t) => t.v.includes("x") && t.c === "")).toBe(true);
  });

  it("matlab: % comments and the transpose-vs-string rule (hub.js)", () => {
    const [l] = tokenize("y = X' * w;   % predict", "matlab");
    expect(of(l, "st")).toEqual([]);
    expect(of(l, "cm")).toEqual(["% predict"]);
    const [m] = tokenize("fprintf('w = %.2f\\n', w(1));", "matlab");
    expect(of(m, "st")).toEqual(["'w = %.2f\\n'"]);
    expect(of(m, "cm")).toEqual([]);
    const [k] = tokenize("for k = 0:3", "matlab");
    expect(of(k, "kw")).toEqual(["for"]);
  });

  it("javascript / typescript: block comments across lines, template strings, keywords", () => {
    const lines = tokenize("const a = `x${1}`; /* start\nend */ let b = 0x1F;", "ts");
    expect(of(lines[0], "kw")).toEqual(["const"]);
    expect(of(lines[0], "st")[0]).toMatch(/^`x/);
    expect(of(lines[1], "cm")).toEqual(["end */"]);
    expect(of(lines[1], "nu")).toEqual(["0x1F"]);
    expect(of(tokenize("interface P { x: number }", "typescript")[0], "kw")).toEqual(["interface", "number"]);
  });

  it("r, java, c/c++, sql and bash", () => {
    expect(of(tokenize("f <- function(x) x + 1 # r", "r")[0], "kw")).toEqual(["function"]);
    expect(of(tokenize("public static int n = 3; // j", "java")[0], "kw")).toEqual(["public", "static", "int"]);
    expect(of(tokenize("for (int i = 0; i < n; i++) {}", "c")[0], "kw")).toEqual(["for", "int"]);
    expect(of(tokenize("std::vector<int> v; // c++", "c++")[0], "cm")).toEqual(["// c++"]);
    const sql = tokenize("SELECT name FROM t WHERE id = 3 -- one", "sql")[0];
    expect(of(sql, "kw")).toEqual(["SELECT", "FROM", "WHERE"]);
    expect(of(sql, "cm")).toEqual(["-- one"]);
    const sh = tokenize('echo "$#" # count', "sh")[0];
    expect(of(sh, "kw")).toEqual(["echo"]);
    expect(of(sh, "cm")).toEqual(["# count"]);
  });

  it("does not colour digits inside identifiers", () => {
    expect(of(tokenize("x2 = s2 + 3", "python")[0], "nu")).toEqual(["3"]);
  });

  it("escapes HTML in highlightHtml", () => {
    const html = highlightHtml('x = "<script>alert(1)</script>" # <b>', "python");
    expect(html).not.toContain("<script>");
    expect(html).not.toContain("<b>");
    expect(html).toContain('<span class="st">&quot;&lt;script&gt;alert(1)&lt;/script&gt;&quot;</span>');
  });

  it("normalises language names", () => {
    expect(normaliseLang("Python")).toBe("python");
    expect(normaliseLang("m")).toBe("matlab");
    expect(normaliseLang("tsx")).toBe("typescript");
    expect(normaliseLang("klingon")).toBe("plain");
    expect(normaliseLang(undefined)).toBe("plain");
  });
});
