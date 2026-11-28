import { describe, expect, it } from "vitest";
import { POLL_FAST_MS, POLL_SLOW_MS, STALL_MS, pollDelay } from "../UnitRoute";

describe("unit page polling", () => {
  it("polls every 2 s while things change, every 30 s once nothing has changed for 10 minutes", () => {
    expect(pollDelay(0)).toBe(POLL_FAST_MS);
    expect(pollDelay(STALL_MS - 1)).toBe(2000);
    expect(pollDelay(STALL_MS)).toBe(POLL_SLOW_MS);
    expect(pollDelay(STALL_MS * 3)).toBe(30000);
  });
});
