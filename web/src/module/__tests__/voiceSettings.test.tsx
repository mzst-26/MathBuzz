import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import * as voice from "../../lib/voice";
import * as install from "../../lib/voiceInstall";
import { parseInstallStatus } from "../../lib/voiceInstall";
import { InstallVoiceCard, VoiceSettings } from "../VoiceSettings";
import { installApi, type InstallEntry } from "../../install/api";

vi.mock("../../lib/voiceInstall", async (original) => ({
  ...(await original<typeof import("../../lib/voiceInstall")>()),
  installStatus: vi.fn(),
  startInstall: vi.fn(),
}));
vi.mock("../../lib/voice", async (original) => ({
  ...(await original<typeof import("../../lib/voice")>()),
  recheckVoice: vi.fn(async () => ({ installed: false, voices: [], detail: "" })),
}));

afterEach(() => {
  vi.restoreAllMocks();
  vi.clearAllMocks();
  vi.useRealTimers();
  document.body.innerHTML = "";
});

const CHOICES = [
  { id: "phonon", label: "Phonon", size: "about 70 MB", licence: "Apache-2.0 (model and voices)", quality: "The most natural voice.", installed: false, command: "./start --get-voice phonon" },
  { id: "piper", label: "Piper", size: "about 65 MB per voice", licence: "GPL-3.0 engine run as its own program", quality: "Very fast.", installed: false, command: "./start --get-voice piper" },
  { id: "kokoro", label: "Kokoro", size: "about 170 MB", licence: "Apache-2.0", quality: "Natural.", installed: true, command: "./start --get-voice kokoro" },
];

function idle(): install.InstallStatus {
  return parseInstallStatus({ state: "idle", running: false, engine: null, percent: null, exit_code: null, log: [], choices: CHOICES });
}

async function mount(node: React.ReactNode) {
  const el = document.createElement("div");
  document.body.appendChild(el);
  const root = createRoot(el);
  await act(async () => { root.render(node); });
  await act(async () => { await Promise.resolve(); });
  return { el, root };
}

it("parses the installer status and keeps only well-formed fields", () => {
  const s = parseInstallStatus({ state: "running", engine: "piper", percent: 142, exit_code: null, log: ["a", 5, "b"], choices: [...CHOICES, { id: "<x>" }] });
  expect(s).toMatchObject({ state: "running", running: true, engine: "piper", percent: 100, log: ["a", "b"] });
  expect(s.choices.map((c) => c.id)).toEqual(["phonon", "piper", "kokoro"]);
  expect(parseInstallStatus("nonsense")).toMatchObject({ state: "idle", running: false, engine: null, choices: [] });
});

it("Install a voice: each missing engine with its size, licence and quality, and the shared one-click Install button", async () => {
  vi.mocked(install.installStatus).mockResolvedValue(idle());
  const one = vi.spyOn(installApi, "one").mockImplementation(async (id: string) => ({
    id, kind: "voice", group: "Voices", name: id, summary: "", sizeMb: 65, licence: "", source: "", needs: [], installed: false, version: "", job: null,
    plan: { available: true, method: "download", admin: false, command: "", note: "", sizeMb: 65 },
  }) as InstallEntry);
  const start = vi.spyOn(installApi, "start").mockRejectedValue(new Error("Another voice is being installed"));
  const { el } = await mount(<InstallVoiceCard prominent />);
  expect(el.textContent).toContain("No voice is installed yet");
  const items = [...el.querySelectorAll(".la-install-list li")];
  // Kokoro is installed already, so it is not offered
  expect(items.map((li) => li.querySelector("b")!.textContent)).toEqual(["Phonon", "Piper"]);
  expect(items[1].textContent).toContain("about 65 MB per voice");
  expect(items[1].textContent).toContain("GPL-3.0");
  expect(items[1].textContent).toContain("Very fast.");
  expect(one).toHaveBeenCalledWith("voice:piper");
  // no command line in the card any more
  expect(el.textContent).not.toContain("./start");
  await act(async () => { items[1].querySelector<HTMLButtonElement>(".la-inst-btn")!.click(); await new Promise((r) => setTimeout(r, 20)); });
  await act(async () => { items[1].querySelector<HTMLButtonElement>(".la-pre .pri")!.click(); });
  await act(async () => { await Promise.resolve(); });
  expect(start).toHaveBeenCalledWith(["voice:piper"]);
  expect(el.textContent).toContain("Another voice is being installed");
});

it("a finished install checks the voices again", async () => {
  vi.mocked(install.installStatus).mockResolvedValue(parseInstallStatus({ state: "done", engine: "kitten", exit_code: 0, log: ["Kitten TTS ready"], choices: CHOICES }));
  const recheck = vi.mocked(voice.recheckVoice);
  const { el } = await mount(<InstallVoiceCard />);
  expect(recheck).toHaveBeenCalled();
  expect(el.textContent).toContain("Kitten TTS installed.");
});

it("read-aloud settings: engine radios, voice, speed, scroll to follow and Close", async () => {
  vi.mocked(install.installStatus).mockResolvedValue(idle());
  const onClose = vi.fn();
  const { el } = await mount(<VoiceSettings onClose={onClose} />);
  expect(el.querySelector("h3")!.textContent).toBe("Read Aloud settings");
  const radios = [...el.querySelectorAll<HTMLInputElement>('input[type="radio"]')];
  expect(radios[0].value).toBe("auto");
  expect(radios.map((r) => r.value)).not.toContain("system");
  expect(el.querySelector("#dp-voice")).not.toBeNull();
  expect(el.querySelector("#dp-rate")).not.toBeNull();
  const follow = el.querySelector<HTMLInputElement>('input[type="checkbox"]')!;
  expect(follow.closest("label")!.textContent).toContain("scroll to follow");
  const before = voice.voicePrefs().follow;
  expect(follow.checked).toBe(before);
  await act(async () => { follow.click(); });
  expect(voice.voicePrefs().follow).toBe(!before);
  expect(follow.checked).toBe(!before);
  const close = [...el.querySelectorAll("button")].find((b) => b.textContent === "Close")!;
  await act(async () => { close.click(); });
  expect(onClose).toHaveBeenCalled();
});

it("without onClose there is no Close button (Display has its own)", async () => {
  vi.mocked(install.installStatus).mockResolvedValue(idle());
  const { el } = await mount(<VoiceSettings />);
  expect([...el.querySelectorAll("button")].some((b) => b.textContent === "Close")).toBe(false);
});
