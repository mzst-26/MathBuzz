import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Suggestion, ToolJob } from "../../tools/api";
import { VisualView } from "../../unit/visuals";
import { parseRoute, paths } from "../../module/router";
import { startToolAction, TOOL_ACTIONS, toolRequest } from "../ToolActions";

const job: ToolJob = {
  id: "j1", tool: "mol3d", action: "render", template: "molecule3d", quality: "preview", cost: "fast", status: "queued",
  progress: 0, message: "", error: null, cached: false, artifact: null,
};

describe("tutor tool actions", () => {
  it("offers draw, run, 3D and flashcards", () => {
    expect(TOOL_ACTIONS.map((a) => a.id)).toEqual(["draw", "run", "3d", "cards"]);
    expect(toolRequest(TOOL_ACTIONS[2], "methane")).toBe("Show in 3D: methane");
  });

  it("suggests with the module id and output, then runs the plan", async () => {
    const suggestion: Suggestion = { pick: { tool: "mol3d", action: "render", by: "rules" },
      plan: { tool: "mol3d", action: "render", template: "molecule3d", params: { molecule: "methane" } } };
    const api = { suggest: vi.fn().mockResolvedValue(suggestion), run: vi.fn().mockResolvedValue(job) };
    const out = await startToolAction(TOOL_ACTIONS[2], "methane", "m1", api);
    expect(api.suggest).toHaveBeenCalledWith("Show in 3D: methane", "m1", "3d");
    expect(api.run).toHaveBeenCalledWith({ tool: "mol3d", action: "render", template: "molecule3d", params: { molecule: "methane" }, moduleId: "m1" });
    expect(out.job?.id).toBe("j1");
  });

  it("explains when no tool fits", async () => {
    const api = { suggest: vi.fn().mockResolvedValue({ pick: { tool: null, action: null, by: "rules" }, plan: null }), run: vi.fn() };
    const out = await startToolAction(TOOL_ACTIONS[0], "x", "m1", api);
    expect(out.job).toBeNull();
    expect(out.message).toMatch(/No installed tool/);
    expect(api.run).not.toHaveBeenCalled();
  });
});

describe("artifact visuals and the tools route", () => {
  it("renders an artifact visual block without crashing", () => {
    const html = renderToString(<VisualView v={{ kind: "artifact", title: "Methane", tool: "mol3d", action: "render", template: "molecule3d",
      toolParams: {}, artifact: { hash: "a".repeat(64), files: ["spec.json"] } }} />);
    expect(html).toContain("vis-artifact");
  });

  it("parses the module tools page", () => {
    expect(parseRoute(paths.tools("m1"))).toEqual({ name: "tools", id: "m1" });
  });
});
