import { describe, expect, it } from "vitest";
import { clock, focusOf } from "../session";

describe("study session", () => {
  it("rates focus from active time and how it ended", () => {
    expect(focusOf(10, 10, "learner")).toBe("short");
    expect(focusOf(900, 1000, "learner", 25)).toBe("good");
    expect(focusOf(300, 300, "learner", 25)).toBe("ok");   // stopped well before the planned time
    expect(focusOf(900, 1000, "learner")).toBe("good");
    expect(focusOf(700, 1000, "learner")).toBe("ok");
    expect(focusOf(500, 1000, "learner")).toBe("low");
    expect(focusOf(990, 1000, "idle")).toBe("low");
  });
  it("shows a clock", () => { expect(clock(125)).toBe("2:05"); });
});
