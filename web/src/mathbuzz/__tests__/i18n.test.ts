import { describe, expect, it } from "vitest";
import { en, es } from "../i18n";

describe("mathbuzz i18n", () => {
  it("has a Spanish string for every English key", () => {
    for (const k of Object.keys(en)) expect(es, `missing es key ${k}`).toHaveProperty(k);
    for (const k of Object.keys(es)) expect(en, `extra es key ${k}`).toHaveProperty(k);
    for (const [k, v] of Object.entries(es)) expect(v.trim().length, k).toBeGreaterThan(0);
  });
});
