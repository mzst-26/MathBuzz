import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Graph, LearningView, Module } from "../../lib/module";
import graph from "../../fixtures/graph-rl.json";
import learning from "../../fixtures/learning-rl.json";
import mod from "../../fixtures/module-rl.json";
import { ConceptMapView } from "../ConceptMap";
import { DashboardView } from "../Dashboard";
import { LearningViewPage } from "../Learning";

const m = mod as unknown as Module;

describe("module screens render from the fixtures", () => {
  it("dashboard", () => {
    const html = renderToString(<DashboardView m={m} />);
    expect(html).toContain("Reinforcement learning");
    expect(html).toContain('class="kpis la-stats"');
    expect(html).toContain("Open MDPs and Bellman");   // the next step is the one primary action
    expect((html.match(/la-btn pri/g) ?? []).length).toBe(1);
    expect(html).toContain("Writing your module, section by section");
    expect(html).toContain("2/6 sections ready");   // per-unit bar while its sections are written
    expect(html).toContain("/m/m-rl/u/u-q#exploration");   // the section being written links to its place
    expect(html).toContain("Which units feed which goal");
    expect(html).toContain('class="y"');
    expect(html).toContain("/m/m-rl/u/u-mdp");
    expect((html.match(/class="card[ "]/g) ?? []).length).toBe(7); // 2 goals + 5 units
  });
  it("dashboard keeps reference and settings behind disclosures", () => {
    const html = renderToString(<DashboardView m={m} onDelete={() => undefined} />);
    expect(html).toMatch(/<details class="la-disc la-disc-inline"><summary><span class="la-disc-t">Which units feed which goal/);
    expect(html).toMatch(/<details class="la-disc la-disc-inline"><summary><span class="la-disc-t">Progress by unit/);
    // the improver polls, so it mounts only when opened
    expect(html).toContain('Improve in the background</span>');
    expect(html).not.toContain("rf-panel");
    expect(html).toContain("Delete this module");
    expect(renderToString(<DashboardView m={m} />)).not.toContain("Delete this module");
  });
  it("concept map", () => {
    const html = renderToString(<ConceptMapView m={m} g={graph as unknown as Graph} />);
    expect(html).toContain("Concept map");
    expect((html.match(/data-node="c-/g) ?? []).length).toBe(8);
    expect(html).toContain('data-node="g:g-task3"');
    expect(html).toContain("kc-b2"); // c-sar is also in u-mdp
    expect(html).toContain("Materials");
    expect(html).toContain('data-node="d:d-l7"');
  });
  it("my learning", () => {
    const html = renderToString(<LearningViewPage m={m} L={learning as unknown as LearningView} />);
    expect(html).toContain("What to do next");
    expect(html).toContain("Revision queue");
    expect(html).toContain("/m/m-rl/u/u-mdp#bellman");
    expect(html).toContain("Mastery by unit");
    expect(html).toContain("Fix your confident errors now");
  });
});
