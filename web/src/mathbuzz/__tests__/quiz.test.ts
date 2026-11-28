import { describe, expect, it } from "vitest";
import { nextStreak, shouldNudge } from "../Quiz";

describe("frustration streak", () => {
  it("nudges after three wrong in a row and resets on a correct answer", () => {
    let s = 0;
    for (const c of [false, false]) s = nextStreak(s, c);
    expect(shouldNudge(s)).toBe(false);
    s = nextStreak(s, false);
    expect(shouldNudge(s)).toBe(true);
    s = nextStreak(s, true);
    expect(s).toBe(0);
    expect(shouldNudge(nextStreak(nextStreak(s, false), false))).toBe(false);
  });
});
