import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { artFor, artIds } from "../AnatomyArt";
import { Anatomy } from "../AnatomyWidget";
import { SortVisualiser } from "../AlgoLabs";
import { ShapeLab, BitFlipper } from "../MathLabs";
import { ColourLab } from "../ArtWidgets";
import { staffStep, TUNINGS } from "../music";

let host: HTMLDivElement;
function mount(el: React.ReactElement) {
  host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  act(() => root.render(el));
  return root;
}
afterEach(() => { host?.remove(); });

describe("visual first widgets", () => {
  it("has a drawing with parts for every illustration id", () => {
    expect(artIds.length).toBeGreaterThanOrEqual(10);
    for (const id of artIds) {
      const art = artFor(id)!;
      expect(art.parts.length).toBeGreaterThanOrEqual(3);
    }
    expect(artFor("nothing")).toBeNull();
  });

  it("renders the heart drawing with its parts", () => {
    mount(<Anatomy spec={{ art: "heart", mode: "explore", animate: false }} report={vi.fn()} />);
    expect(host.querySelector("svg")).toBeTruthy();
    expect(host.textContent).toMatch(/The heart/);
    expect(host.textContent).toMatch(/1234567/);
  });

  it("renders the sorting bars", () => {
    mount(<SortVisualiser spec={{ algorithms: ["bubble", "quick"], size: 10 }} report={vi.fn()} />);
    expect(host.querySelectorAll("button").length).toBeGreaterThan(1);
  });

  it("renders the shape and bit labs", () => {
    mount(<ShapeLab spec={{ sides: 3, show: ["sides", "area"], goal: { measure: "area", value: 12 } }} report={vi.fn()} />);
    expect(host.querySelector("svg")).toBeTruthy();
    host.remove();
    mount(<BitFlipper spec={{ bits: 8, target: 13 }} report={vi.fn()} />);
    expect(host.textContent).toMatch(/13/);
  });

  it("renders the colour lab", () => {
    mount(<ColourLab spec={{ hue: 210, sat: 70, light: 50, scheme: "complementary" }} report={vi.fn()} />);
    expect(host.querySelector("input")).toBeTruthy();
  });

  it("knows the guitar tuning and the staff step of middle C", () => {
    expect(TUNINGS.guitar.strings).toEqual([40, 45, 50, 55, 59, 64]);
    expect(staffStep(60)).not.toBe(staffStep(62));
  });
});
