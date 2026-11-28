import { afterEach, expect, it, vi } from "vitest";
import * as voice from "../voice";
import { dismissNeedsVoice, getSpeechState, pauseSpeaking, resumeSpeaking, setRate, skip, speakElement, stopSpeaking } from "../speech";

vi.mock("../voice", () => ({
  say: vi.fn(async () => {}),
  stop: vi.fn(),
  pauseVoice: vi.fn(),
  resumeVoice: vi.fn(),
  prefetchVoice: vi.fn(),
  setVoicePrefs: vi.fn(),
  voiceInfo: vi.fn(() => ({ engine: "phonon", voice: "Maeve", ready: true, detail: "", needsInstall: false })),
  voicePrefs: vi.fn(() => ({ v: 3, engine: "auto", voices: {}, rate: 1, follow: true })),
  lastVoiceStats: vi.fn(() => ({ engine: "phonon" })),
}));

const tick = () => new Promise((r) => setTimeout(r, 0));

afterEach(() => {
  stopSpeaking();
  dismissNeedsVoice();
  vi.clearAllMocks();
  document.body.innerHTML = "";
});

function page(): HTMLElement {
  const el = document.createElement("div");
  el.innerHTML = '<p class="lead">First block here.</p><div class="step">Second block here.</div>';
  document.body.appendChild(el);
  return el;
}

it("scroll to follow: the block being read scrolls into view only when the setting is on", async () => {
  const scrolled: string[] = [];
  Element.prototype.scrollIntoView = function (this: Element) { scrolled.push(this.className); };
  speakElement(page());
  await tick();
  expect(scrolled.length).toBeGreaterThan(0);
  scrolled.length = 0;
  vi.mocked(voice.voicePrefs).mockReturnValue({ v: 3, engine: "auto", voices: {}, rate: 1, follow: false });
  speakElement(page());
  await tick();
  expect(scrolled).toEqual([]);
  // the highlight is cleared once reading ends
  expect(document.querySelector(".reading")).toBeNull();
});

it("with no voice installed nothing is spoken and the state asks for an install", async () => {
  vi.mocked(voice.voiceInfo).mockReturnValue({ engine: "none", voice: "", ready: false, detail: "", needsInstall: true });
  speakElement(page());
  expect(voice.say).not.toHaveBeenCalled();
  expect(getSpeechState()).toMatchObject({ speaking: false, needsVoice: true });
  dismissNeedsVoice();
  expect(getSpeechState().needsVoice).toBe(false);
});

it("a read-aloud that found no voice after checking stops and asks for an install", async () => {
  vi.mocked(voice.voiceInfo).mockReturnValueOnce({ engine: "none", voice: "", ready: false, detail: "", needsInstall: false })
    .mockReturnValue({ engine: "none", voice: "", ready: false, detail: "", needsInstall: true });
  vi.mocked(voice.lastVoiceStats).mockReturnValue({ engine: "none" } as voice.VoiceStats);
  speakElement(page());
  await tick();
  await tick();
  expect(voice.say).toHaveBeenCalledTimes(1);
  expect(getSpeechState()).toMatchObject({ speaking: false, needsVoice: true });
});

// say() that stays open until its signal aborts or the test releases it, like a sentence being spoken
function hold() {
  vi.mocked(voice.voiceInfo).mockReturnValue({ engine: "phonon", voice: "Maeve", ready: true, detail: "", needsInstall: false });
  vi.mocked(voice.lastVoiceStats).mockReturnValue({ engine: "phonon" } as voice.VoiceStats);
  vi.mocked(voice.voicePrefs).mockReturnValue({ v: 3, engine: "auto", voices: {}, rate: 1, follow: true });
  const spoken: string[] = [];
  const release: Array<() => void> = [];
  vi.mocked(voice.say).mockImplementation((text, o) => new Promise<void>((res) => {
    spoken.push(text);
    release.push(res);
    o?.signal?.addEventListener("abort", () => res(), { once: true });
  }));
  return { spoken, finishCurrent: () => release[release.length - 1]?.() };
}
function longPage(): HTMLElement {
  const el = document.createElement("div");
  el.innerHTML = '<p class="lead">' + ["Alpha one is here and long enough to stand alone as a group of words that is quite long and goes on a little further than before.",
    "Beta two is here and also long enough to stand alone as a group of words that is quite long and goes on a little further than before.",
    "Gamma three is here and again long enough to stand alone as a group of words that is quite long and goes on a little further than before."].join(" ") + "</p>";
  document.body.appendChild(el);
  return el;
}

it("state machine: pause and resume go to the voice player and flip the state; stop resets", async () => {
  hold();
  speakElement(page(), "o", "T");
  await tick();
  expect(getSpeechState()).toMatchObject({ speaking: true, paused: false, owner: "o", index: 0 });
  pauseSpeaking();
  expect(voice.pauseVoice).toHaveBeenCalledTimes(1);
  expect(getSpeechState().paused).toBe(true);
  pauseSpeaking(); // already paused: no second call
  expect(voice.pauseVoice).toHaveBeenCalledTimes(1);
  resumeSpeaking();
  expect(voice.resumeVoice).toHaveBeenCalledTimes(1);
  expect(getSpeechState().paused).toBe(false);
  stopSpeaking();
  expect(getSpeechState()).toMatchObject({ speaking: false, paused: false, owner: null, index: 0, total: 0 });
  pauseSpeaking(); // nothing playing: ignored
  expect(voice.pauseVoice).toHaveBeenCalledTimes(1);
});

it("skip moves by sentence both ways, resumes a paused read, clamps at the start and stops past the end", async () => {
  const h = hold();
  speakElement(longPage());
  await tick();
  expect(getSpeechState().total).toBe(3);
  expect(h.spoken[0]).toMatch(/^Alpha/);
  skip(1);
  await tick();
  expect(h.spoken[1]).toMatch(/^Beta/);
  expect(getSpeechState().index).toBe(1);
  pauseSpeaking();
  skip(1);
  await tick();
  expect(h.spoken[2]).toMatch(/^Gamma/);
  expect(getSpeechState()).toMatchObject({ index: 2, paused: false });
  skip(-5);
  await tick();
  expect(h.spoken[3]).toMatch(/^Alpha/);
  expect(getSpeechState().index).toBe(0);
  skip(3); // past the end
  expect(getSpeechState().speaking).toBe(false);
});

it("a sentence that ends by itself moves the progress on, and the last one ends the read", async () => {
  const h = hold();
  speakElement(longPage());
  await tick();
  h.finishCurrent();
  await tick();
  expect(getSpeechState().index).toBe(1);
  h.finishCurrent(); await tick();
  h.finishCurrent(); await tick();
  expect(getSpeechState().speaking).toBe(false);
});

it("setRate saves the speed and restarts the sentence being spoken at it; idle it only saves", async () => {
  const h = hold();
  setRate(1.3);
  expect(voice.setVoicePrefs).toHaveBeenCalledWith({ rate: 1.3 });
  expect(voice.say).not.toHaveBeenCalled();
  speakElement(longPage());
  await tick();
  setRate(0.8);
  await tick();
  expect(h.spoken).toHaveLength(2);
  expect(h.spoken[1]).toBe(h.spoken[0]);
  expect(getSpeechState().index).toBe(0);
});
