import { describe, expect, it } from "vitest";
import { estimate, timeText } from "../precheckRules";

describe("download check", () => {
  it("estimates time and battery and advises", () => {
    const ok = estimate(3400, { mbps: 100, battery: { percent: 80, charging: true } });
    expect(ok.minutes).toBe(5);
    expect(ok.drain).toBeNull();
    expect(ok.level).toBe("ok");
    const low = estimate(20000, { mbps: 20, battery: { percent: 20, charging: false } });
    expect(low.level).toBe("stop");
    expect(low.tips.join(" ")).toContain("Plug in first");
    expect(estimate(100, { mbps: null, battery: null }).level).toBe("warn");
    expect(timeText(90)).toBe("about 1.5 h");
  });
});
