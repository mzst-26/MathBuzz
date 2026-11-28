import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import * as speech from "../../lib/speech";
import { ReadAloudBar } from "../ReadAloudBar";
import { ReadAloudSettingsHost } from "../ReadAloudSettingsHost";
import { OPEN_EVENT, readHighlight, writeHighlight } from "../prefs";
import { rateLabel, stepRate } from "../rates";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let prefs = { v: 3 as const, engine: "auto" as const, voices: {}, rate: 1, follow: true };
let state: speech.SpeechState;
const base: speech.SpeechState = { speaking: false, paused: false, owner: null, title: "", needsVoice: false, index: 0, total: 0 };
vi.mock("../../lib/voice", async (o) => ({ ...(await o<typeof import("../../lib/voice")>()), useVoicePrefs: () => prefs }));
vi.mock("../../lib/speech", async (o) => {
  const real = await o<typeof import("../../lib/speech")>();
  return { ...real, useSpeech: () => state, pauseSpeaking: vi.fn(), resumeSpeaking: vi.fn(), stopSpeaking: vi.fn(), skip: vi.fn(), setRate: vi.fn(), speakElements: vi.fn() };
});
vi.mock("../../module/VoiceSettings", () => ({ VoiceSettings: ({ onClose }: { onClose?: () => void }) => (
  <section><h3 id="dp-voice-h">Read Aloud settings</h3><input aria-label="x" /><button type="button" onClick={onClose}>Close</button></section>) }));

beforeEach(() => { state = base; prefs = { ...prefs, rate: 1 }; });
afterEach(() => { vi.clearAllMocks(); document.body.innerHTML = ""; localStorage.clear(); });

async function mount(node: React.ReactNode) {
  const el = document.createElement("div");
  document.body.appendChild(el);
  const root = createRoot(el);
  await act(async () => { root.render(node); });
  return el;
}
const btn = (el: HTMLElement, label: string) => el.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`)!;

it("idle: only Play (with a target), speed and the gear are enabled; Play reads the target", async () => {
  const target = document.createElement("div");
  const el = await mount(<ReadAloudBar target={() => [target]} owner="s1" title="Step 1" />);
  expect(el.querySelector('[role="group"]')!.getAttribute("aria-label")).toBe("Read aloud: Step 1");
  expect(btn(el, "Stop").disabled).toBe(true);
  expect(btn(el, "Next sentence").disabled).toBe(true);
  expect(btn(el, "Play").disabled).toBe(false);
  expect(el.querySelector("output")!.textContent).toBe("1x");
  await act(async () => btn(el, "Play").click());
  expect(speech.speakElements).toHaveBeenCalledWith([target], "s1", "Step 1");
});

it("reading: Pause, Stop, skips, speed steps and progress", async () => {
  state = { ...base, speaking: true, owner: "s1", index: 1, total: 4 };
  const el = await mount(<ReadAloudBar owner="s1" />);
  await act(async () => btn(el, "Pause").click());
  expect(speech.pauseSpeaking).toHaveBeenCalled();
  await act(async () => btn(el, "Stop").click());
  expect(speech.stopSpeaking).toHaveBeenCalled();
  await act(async () => btn(el, "Next sentence").click());
  expect(speech.skip).toHaveBeenLastCalledWith(1);
  await act(async () => btn(el, "Previous sentence").click());
  expect(speech.skip).toHaveBeenLastCalledWith(-1);
  await act(async () => btn(el, "Slower").click());
  expect(speech.setRate).toHaveBeenLastCalledWith(0.9);
  await act(async () => btn(el, "Faster").click());
  expect(speech.setRate).toHaveBeenLastCalledWith(1.15);
  const bar = el.querySelector('[role="progressbar"]')!;
  expect(bar.getAttribute("aria-valuetext")).toBe("Sentence 2 of 4");
  expect(Number(bar.getAttribute("aria-valuenow"))).toBeGreaterThan(25);
});

it("paused: the main button says Resume; previous is off on the first sentence", async () => {
  state = { ...base, speaking: true, paused: true, owner: null, index: 0, total: 3 };
  const el = await mount(<ReadAloudBar />);
  expect(btn(el, "Previous sentence").disabled).toBe(true);
  await act(async () => btn(el, "Resume").click());
  expect(speech.resumeSpeaking).toHaveBeenCalled();
});

it("a bar with an owner stays idle while another owner is read", async () => {
  state = { ...base, speaking: true, owner: "other", index: 0, total: 2 };
  const el = await mount(<ReadAloudBar owner="mine" target={() => []} />);
  expect(btn(el, "Stop").disabled).toBe(true);
  expect(btn(el, "Play")).not.toBeNull();
});

it("the gear opens the Read Aloud settings panel; Escape closes it and returns focus", async () => {
  const el = await mount(<><ReadAloudBar /><ReadAloudSettingsHost /></>);
  expect(document.getElementById("la-ra-pop")).toBeNull();
  const gear = btn(el, "Read Aloud settings");
  gear.focus();
  await act(async () => gear.click());
  const pop = document.getElementById("la-ra-pop")!;
  expect(pop.getAttribute("role")).toBe("dialog");
  expect(pop.querySelector("h3")!.textContent).toBe("Read Aloud settings");
  await act(async () => { pop.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
  expect(document.getElementById("la-ra-pop")).toBeNull();
  expect(document.activeElement).toBe(gear);
  await act(async () => { window.dispatchEvent(new Event(OPEN_EVENT)); });
  expect(document.getElementById("la-ra-pop")).not.toBeNull();
});

it("speed steps and labels; highlight preference defaults on", () => {
  expect(stepRate(1, -1)).toBe(0.9);
  expect(stepRate(1.15, 1)).toBe(1.3);
  expect(stepRate(0.7, -1)).toBe(0.7);
  expect(stepRate(1.5, 1)).toBe(1.5);
  expect(stepRate(1.05, 1)).toBe(1.15);
  expect(rateLabel(0.8)).toBe("0.8x");
  expect(rateLabel(1.15)).toBe("1.15x");
  expect(readHighlight()).toBe(true);
  writeHighlight(false);
  expect(readHighlight()).toBe(false);
});
