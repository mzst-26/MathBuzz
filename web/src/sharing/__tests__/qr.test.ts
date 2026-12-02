import { describe, expect, it } from "vitest";
import { makeQr, qrSvg } from "../qr";
import reference from "./qr-reference.json";

const rowsOf = (g: boolean[][]) => g.map((r) => r.map((x) => (x ? "1" : "0")).join(""));
type Ref = { text: string; version: number; masks: string[][] };

describe("local QR encoder", () => {
  it("matches a reference encoder module for module, for every mask (byte mode, level M)", () => {
    for (const item of reference as Ref[]) {
      for (let mask = 0; mask < 8; mask++) {
        const grid = makeQr(item.text, mask);
        expect(grid.length, item.text.slice(0, 20)).toBe(17 + 4 * item.version);
        expect(rowsOf(grid), `${item.text.slice(0, 20)} mask ${mask}`).toEqual(item.masks[mask]);
      }
    }
  });
  it("picks one of the valid masks and keeps the finder patterns", () => {
    const grid = makeQr("http://192.168.1.20:51234/token/x.mbcourse");
    const n = grid.length;
    for (const [r, c] of [[0, 0], [0, n - 7], [n - 7, 0]]) {
      expect(grid[r][c] && grid[r + 6][c + 6] && grid[r][c + 6] && grid[r + 6][c]).toBe(true);
      expect(grid[r + 3][c + 3]).toBe(true);
      expect(grid[r + 1][c + 1]).toBe(false);
    }
  });
  it("refuses text that does not fit instead of drawing a wrong code", () => {
    expect(() => makeQr("x".repeat(214))).toThrow(/too long/);
  });
  it("draws an svg with the quiet zone and no external references", () => {
    const svg = qrSvg("http://192.168.1.5:5000/abc/x.mbcourse");
    expect(svg.startsWith("<svg")).toBe(true);
    expect(svg).not.toMatch(/https?:\/\/(?!www\.w3\.org)/);
    expect(svg).not.toContain("<script");
  });
});
