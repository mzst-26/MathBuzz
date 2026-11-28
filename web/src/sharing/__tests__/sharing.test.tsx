import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ImportDone, InspectResult, LanInfo, Preview, SharingApi } from "../api";
import { filenameOf } from "../api";
import { ImportPage } from "../ImportPage";
import { ShareDialog } from "../ShareDialog";
import { clockText, countsLine, modeOf, sizeText } from "../text";
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const preview = (o: Partial<Preview> = {}): Preview => ({
  title: "Reinforcement learning", description: "Learn RL", level: "beginner", subject: "ai", courseId: "id1",
  createdAt: 1, createdWith: { app: "learn-anything", version: "4.0" }, packageVersion: 1, schemaVersion: 1,
  upgradedFrom: null, counts: { units: 2, sections: 3, exercises: 1 }, units: [{ title: "Rewards", sections: 2 }, { title: "Returns", sections: 1 }],
  warnings: [], fingerprint: "a".repeat(64), size: 2048,
  verification: { files: 3, hashesOk: true, schemaOk: true, linksOk: true }, conflicts: [], ...o,
});
function fakeApi(o: Partial<SharingApi> = {}): SharingApi & { imports: [string, string, boolean][] } {
  const imports: [string, string, boolean][] = [];
  return {
    imports,
    exportCourse: async () => ({ blob: new Blob(["x"]), filename: "rl.lacourse" }),
    inspect: async () => ({ ok: true, preview: preview(), uploadId: "u".repeat(32) } as InspectResult),
    importCourse: async (u, m, c) => { imports.push([u, m, c]); return { spaceId: "s2", title: "Reinforcement learning", mode: "copy", replacedUnits: 0, units: 2, warnings: [] } as ImportDone; },
    lanStart: async () => ({ active: true, url: "http://192.168.1.5:5555/tok/rl.lacourse", expiresAt: Date.now() / 1000 + 900, downloads: 0 } as LanInfo),
    lanStatus: async () => ({ active: false }),
    lanStop: async () => ({ active: false }),
    ...o,
  };
}

let host: HTMLDivElement | null = null;
let root: Root | null = null;
afterEach(() => { vi.restoreAllMocks(); act(() => root?.unmount()); host?.remove(); host = null; root = null; });
function mount(el: React.ReactNode) {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
}
const until = async (f: () => boolean, ms = 2000) => {
  const t = Date.now();
  while (!f()) {
    if (Date.now() - t > ms) throw new Error("timed out: " + document.body.innerHTML.slice(0, 1500));
    await act(() => new Promise((r) => setTimeout(r, 10)));
  }
};
const btn = (text: string) => [...document.querySelectorAll("button")].find((b) => b.textContent?.includes(text)) as HTMLButtonElement;
const radio = (i: number) => document.querySelectorAll<HTMLInputElement>("input[type=radio]")[i];
async function pickFile(name = "c.lacourse") {
  const input = document.querySelector<HTMLInputElement>("input[type=file]")!;
  const file = new File(["zip"], name);
  Object.defineProperty(input, "files", { value: [file], configurable: true });
  await act(async () => { input.dispatchEvent(new Event("change", { bubbles: true })); });
}

describe("helpers", () => {
  it("formats sizes, countdowns and counts", () => {
    expect(sizeText(512)).toBe("512 B");
    expect(sizeText(2048)).toBe("2.0 KB");
    expect(clockText(845)).toBe("14:05");
    expect(clockText(-3)).toBe("0:00");
    expect(countsLine({ units: 1, sections: 3, exercises: 0 })).toBe("1 unit, 3 sections");
  });
  it("only gives a mode for a real, confirmed choice", () => {
    expect(modeOf({ kind: "none" })).toBeNull();
    expect(modeOf({ kind: "copy" })).toBe("copy");
    expect(modeOf({ kind: "replace", spaceId: "s1", confirmed: false })).toBeNull();
    expect(modeOf({ kind: "replace", spaceId: "s1", confirmed: true })).toBe("replace:s1");
    expect(modeOf({ kind: "replace", spaceId: "", confirmed: true })).toBeNull();
  });
  it("reads a safe file name from the header", () => {
    expect(filenameOf('attachment; filename="rl-ab12.lacourse"')).toBe("rl-ab12.lacourse");
    expect(filenameOf('attachment; filename="../evil.exe"')).toBe("course.lacourse");
    expect(filenameOf(null)).toBe("course.lacourse");
  });
});

describe("ImportPage", () => {
  it("shows the preview and checks, and imports nothing until a choice is made", async () => {
    const api = fakeApi();
    mount(<ImportPage api={api} />);
    await pickFile();
    await until(() => (document.body.textContent ?? "").includes("Reinforcement learning"));
    const text = document.body.textContent ?? "";
    expect(text).toContain("2 units, 3 sections, 1 exercise");
    expect(text).toContain("Every file matches its fingerprint (3 files)");
    expect(btn("Import").disabled).toBe(true);
    expect(radio(0).checked).toBe(false);
    expect(radio(1).disabled).toBe(true);
    act(() => radio(0).click());
    expect(btn("Import").disabled).toBe(false);
    await act(async () => btn("Import").click());
    await until(() => (document.body.textContent ?? "").includes("Imported"));
    expect(api.imports).toEqual([["u".repeat(32), "copy", false]]);
  });

  it("warns about a course you already have and needs a confirmation for replace", async () => {
    const api = fakeApi({
      inspect: async () => ({ ok: true, uploadId: "u".repeat(32),
        preview: preview({ conflicts: [{ spaceId: "s1", title: "Reinforcement learning", reasons: ["same course id"] }] }) }),
    });
    mount(<ImportPage api={api} />);
    await pickFile();
    await until(() => (document.body.textContent ?? "").includes("You already have"));
    expect(document.body.textContent).toContain("it has the same course id");
    expect(radio(1).disabled).toBe(false);
    act(() => radio(1).click());
    expect(btn("Replace the course").disabled).toBe(true);
    act(() => document.querySelector<HTMLInputElement>("input[type=checkbox]")!.click());
    expect(btn("Replace the course").disabled).toBe(false);
    await act(async () => btn("Replace the course").click());
    await until(() => api.imports.length === 1);
    expect(api.imports[0]).toEqual(["u".repeat(32), "replace:s1", true]);
  });

  it("shows clear errors and offers no import for a bad file", async () => {
    const api = fakeApi({ inspect: async () => ({ ok: false, errors: ["The package failed its integrity check", "course.json was changed after the package was made"] }) });
    mount(<ImportPage api={api} />);
    await pickFile();
    await until(() => !!document.querySelector("[role=alert]"));
    expect(document.body.textContent).toContain("The package failed its integrity check");
    expect(document.body.textContent).toContain("course.json was changed");
    expect(document.body.textContent).toContain("Nothing was changed");
    expect(btn("Import")).toBeUndefined();
  });

  it("shows a request error from the server", async () => {
    const api = fakeApi({ inspect: async () => { throw new Error("Choose a course package file"); } });
    mount(<ImportPage api={api} />);
    await pickFile();
    await until(() => (document.body.textContent ?? "").includes("Choose a course package file"));
  });
});

describe("ShareDialog", () => {
  it("is private by wording, exports a file and keeps the link off by default", async () => {
    const api = fakeApi();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const created = vi.fn(() => "blob:x");
    (URL as unknown as { createObjectURL: unknown }).createObjectURL = created;
    (URL as unknown as { revokeObjectURL: unknown }).revokeObjectURL = () => undefined;
    mount(<ShareDialog spaceId="s1" title="RL" api={api} onClose={() => undefined} />);
    const text = document.body.textContent ?? "";
    expect(text).toContain("never in it");
    expect(text).toContain("Off until you switch it on");
    expect(document.querySelector(".sh-qr")).toBeNull();
    await act(async () => btn("Save course file").click());
    await until(() => (document.body.textContent ?? "").includes("Saved rl.lacourse"));
    expect(created).toHaveBeenCalled();
  });

  it("switches the link on, shows a local QR code and the countdown, and off again", async () => {
    const stop = vi.fn(async () => ({ active: false } as LanInfo));
    const api = fakeApi({ lanStop: stop });
    mount(<ShareDialog spaceId="s1" title="RL" api={api} onClose={() => undefined} />);
    await act(async () => btn("Switch the link on").click());
    await until(() => !!document.querySelector(".sh-qr"));
    const img = document.querySelector<HTMLImageElement>(".sh-qr")!;
    expect(img.src.startsWith("data:image/svg+xml")).toBe(true);
    expect(document.body.textContent).toContain("http://192.168.1.5:5555/tok/rl.lacourse");
    expect(document.body.textContent).toMatch(/Switches off in 1[45]:\d\d/);
    await act(async () => btn("Switch the link off").click());
    await until(() => !document.querySelector(".sh-qr"));
    expect(stop).toHaveBeenCalled();
  });

  it("switches the link off when the dialog is closed", async () => {
    const stop = vi.fn(async () => ({ active: false } as LanInfo));
    const closed = vi.fn();
    mount(<ShareDialog spaceId="s1" title="RL" api={fakeApi({ lanStop: stop })} onClose={closed} />);
    await act(async () => btn("Switch the link on").click());
    await until(() => !!document.querySelector(".sh-qr"));
    act(() => btn("Done").click());
    expect(stop).toHaveBeenCalled();
    expect(closed).toHaveBeenCalled();
  });

  it("offers the finished part when the course is still being built", async () => {
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const calls: boolean[] = [];
    const api = fakeApi({
      exportCourse: async (_s, partial) => {
        calls.push(partial);
        if (!partial) throw new Error("The course is still being built (not finished: Unit 3).");
        return { blob: new Blob(["x"]), filename: "rl.lacourse" };
      },
    });
    (URL as unknown as { createObjectURL: unknown }).createObjectURL = () => "blob:x";
    (URL as unknown as { revokeObjectURL: unknown }).revokeObjectURL = () => undefined;
    mount(<ShareDialog spaceId="s1" title="RL" api={api} onClose={() => undefined} />);
    await act(async () => btn("Save course file").click());
    await until(() => !!btn("Export the finished part only"));
    expect(document.querySelector("[role=alert]")!.textContent).toContain("still being built");
    await act(async () => btn("Export the finished part only").click());
    await until(() => calls.length === 2);
    expect(calls).toEqual([false, true]);
  });
});
