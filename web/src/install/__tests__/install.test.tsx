import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { installApi, sizeText, type InstallCatalogue, type InstallEntry, type InstallJob } from "../api";
import { InstallButton } from "../InstallButton";
import { HardwareCard, InstallsPage, groupEntries, starterRemaining } from "../InstallsPage";
import { buttonView, followJob } from "../installView";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function entry(extra: Partial<InstallEntry> = {}): InstallEntry {
  return {
    id: "tool:graphviz", kind: "tool", group: "Tools", name: "Graphviz", summary: "diagrams", sizeMb: 30, licence: "EPL-1.0",
    source: "https://graphviz.org", needs: [], installed: false, version: "", job: null,
    plan: { available: true, method: "brew", admin: false, command: "brew install graphviz", note: "", sizeMb: 30 },
    ...extra,
  };
}

function job(state: InstallJob["state"], items: Partial<InstallJob["items"][0]>[] = [], extra: Partial<InstallJob> = {}): InstallJob {
  return {
    id: "j1", ids: ["tool:graphviz"], state, percent: 0, log: [], error: "", attention: [],
    items: items.map((i) => ({ id: "tool:graphviz", name: "Graphviz", state: "running", percent: 0, message: "", command: "", admin: false, sizeMb: 30, ...i })),
    ...extra,
  };
}

describe("buttonView", () => {
  it("shows Install with the size, Installed, and loading", () => {
    expect(buttonView(entry(), null, "").kind).toBe("install");
    expect(buttonView(entry({ installed: true }), null, "").label).toBe("Installed");
    expect(buttonView(null, null, "").kind).toBe("loading");
  });

  it("shows progress while a job runs and waiting while it is queued behind another", () => {
    const running = buttonView(entry(), job("running", [{ percent: 42.4, message: "pulling" }]), "");
    expect(running).toMatchObject({ kind: "running", percent: 42, message: "pulling" });
    expect(buttonView(entry(), job("queued", [{ state: "pending" }]), "").label).toBe("Waiting");
  });

  it("shows the copy command when an administrator is needed, before and after a job", () => {
    const plan = { available: true, method: "apt", admin: true, command: "sudo apt-get install -y graphviz", note: "Needs admin", sizeMb: 30 };
    expect(buttonView(entry({ plan }), null, "")).toMatchObject({ kind: "admin", command: "sudo apt-get install -y graphviz" });
    const done = job("done", [{ state: "needsAdmin", admin: true, command: "sudo apt-get install -y graphviz" }]);
    expect(buttonView(entry({ plan }), done, "").kind).toBe("admin");
  });

  it("shows errors with Retry and a manual note when there is no recipe", () => {
    expect(buttonView(entry(), null, "Download failed")).toMatchObject({ kind: "error", message: "Download failed" });
    const failed = job("failed", [{ state: "failed", message: "brew stopped" }], { error: "brew stopped" });
    expect(buttonView(entry(), failed, "")).toMatchObject({ kind: "error", label: "Retry", message: "brew stopped" });
    const manual = entry({ plan: { available: false, method: "manual", admin: false, command: "", note: "Install Homebrew first", sizeMb: 0 } });
    expect(buttonView(manual, null, "")).toMatchObject({ kind: "manual", message: "Install Homebrew first" });
  });
});

describe("followJob", () => {
  it("polls until the job ends", async () => {
    const states = [job("running"), job("running"), job("done")];
    const seen: string[] = [];
    let i = 0;
    const end = await followJob(job("queued"), {
      fetchJob: async () => states[i++], sleep: async () => undefined, onUpdate: (j) => seen.push(j.state), cancelled: () => false,
    });
    expect(end?.state).toBe("done");
    expect(seen).toEqual(["queued", "running", "running", "done"]);
  });

  it("gives up after repeated network errors and stops when cancelled", async () => {
    const fail = { fetchJob: async () => { throw new Error("down"); }, sleep: async () => undefined, onUpdate: () => undefined, cancelled: () => false };
    expect(await followJob(job("running"), fail)).toBeNull();
    expect(await followJob(job("running"), { ...fail, cancelled: () => true })).toBeNull();
  });
});

describe("rendering", () => {
  it("renders the button with the size", () => {
    const html = renderToString(<InstallButton id="tool:graphviz" entry={entry()} />).replace(/<!-- -->/g, "");
    expect(html).toContain("Install (30 MB)");
    expect(html).toContain('aria-label="Install Graphviz"');
  });

  it("lists everything by group on the Installs page with the starter set", () => {
    const cat: InstallCatalogue = {
      env: { os: "linux", arch: "x86_64", managers: ["apt"], memoryGb: 16, isRoot: false },
      components: [entry(), entry({ id: "voice:phonon", kind: "voice", group: "Voices", name: "Phonon", sizeMb: 70 }),
        entry({ id: "model:qwen3:8b", kind: "model", group: "Models", name: "qwen3:8b", sizeMb: 5200, installed: true })],
      starter: { ids: ["voice:phonon", "model:qwen3:8b", "tool:graphviz"], preload: "model:qwen3:8b" },
    };
    expect(groupEntries(cat.components).map((g) => g.group)).toEqual(["Voices", "Models", "Tools"]);
    expect(starterRemaining(cat)).toEqual({ ids: ["voice:phonon", "tool:graphviz"], mb: 100 });
    const html = renderToString(<InstallsPage initial={cat} />).replace(/<!-- -->/g, "");
    expect(html).toContain("16 GB memory");
    expect(html).toContain("2 parts for this computer · 100 MB");
    expect(html).toContain("Phonon");   // the first kind is open
    expect(html).toContain("Models<small>1/1</small>");
  });

  it("formats sizes", () => {
    expect(sizeText(0)).toBe("");
    expect(sizeText(70)).toBe("70 MB");
    expect(sizeText(5200)).toBe("5.2 GB");
  });
});

describe("the button in the browser", () => {
  afterEach(() => vi.restoreAllMocks());

  it("installs: click, progress, then Installed", async () => {
    const start = vi.spyOn(installApi, "start").mockResolvedValue(job("running", [{ percent: 30 }]));
    vi.spyOn(installApi, "job").mockResolvedValue(job("done", [{ state: "installed", percent: 100 }], { percent: 100 }));
    vi.spyOn(installApi, "one").mockResolvedValue(entry({ installed: true }));
    const box = document.createElement("div");
    document.body.appendChild(box);
    const root = createRoot(box);
    await act(async () => { root.render(<InstallButton id="tool:graphviz" entry={entry()} />); });
    const button = box.querySelector("button") as HTMLButtonElement;
    expect(button.textContent).toContain("Install");
    await act(async () => { button.click(); await new Promise((r) => setTimeout(r, 20)); });
    // the speed and battery check comes first, then Download starts it
    await act(async () => { box.querySelector<HTMLButtonElement>(".la-pre .pri")!.click(); await new Promise((r) => setTimeout(r, 1100)); });
    expect(start).toHaveBeenCalledWith(["tool:graphviz"]);
    expect(box.textContent).toContain("Installed");
    root.unmount();
  });

  it("shows the reason and Retry when the install fails to start", async () => {
    vi.spyOn(installApi, "start").mockRejectedValue(new Error("Unknown component"));
    const box = document.createElement("div");
    document.body.appendChild(box);
    const root = createRoot(box);
    await act(async () => { root.render(<InstallButton id="tool:graphviz" entry={entry()} />); });
    await act(async () => { (box.querySelector("button") as HTMLButtonElement).click(); await new Promise((r) => setTimeout(r, 20)); });
    await act(async () => { box.querySelector<HTMLButtonElement>(".la-pre .pri")!.click(); });
    expect(box.textContent).toContain("Unknown component");
    expect(box.textContent).toContain("Retry");
    root.unmount();
  });

  it("shows this computer", () => {
    const hw = { gpu: "metal" as const, gpuName: "Apple M1 Max", vramGb: 64, cpuCores: 10, ramGb: 64, ollama: [{ name: "m", gpuPercent: 100 }] };
    const html = renderToString(<HardwareCard hw={hw} />).replace(/<!-- -->/g, "");
    expect(html).toContain("Apple M1 Max");
    expect(html).toContain("AI runs on GPU (100% of model in GPU memory)");
  });
});
