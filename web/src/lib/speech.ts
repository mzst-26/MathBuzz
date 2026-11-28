// Read-aloud, ported from the Study Hub's hub.js initTTS. The sound comes from lib/voice.ts (a local voice: Phonon,
// Pocket TTS, Kokoro, Kitten TTS or Piper), so Listen sounds the same everywhere, videos included. There is no browser
// speech: with no voice installed, nothing is spoken and the state says needsVoice (the UI shows "Install a voice").
// speakElement(el) reads the readable blocks inside el (.lead, .step, .readable, quiz checks) in order; equations and
// code are spoken from their data-say text, controls (.noread, buttons, level pills) are skipped. The block being read
// gets the .reading class (hub.css).
import { useSyncExternalStore } from "react";
import { readHighlight } from "../readaloud/prefs";
import { lastVoiceStats, pauseVoice, prefetchVoice, resumeVoice, say, setVoicePrefs, stop as stopVoice, voiceInfo, voicePrefs } from "./voice";

// needsVoice: a read-aloud was asked for but no local voice is installed
// index/total: the sentence being read and how many there are (the progress line of the Read Aloud controls)
export interface SpeechState { speaking: boolean; paused: boolean; owner: string | null; title: string; needsVoice: boolean; index: number; total: number }

let state: SpeechState = { speaking: false, paused: false, owner: null, title: "", needsVoice: false, index: 0, total: 0 };
const subs = new Set<() => void>();
const set = (s: Partial<SpeechState>) => { state = { ...state, ...s }; subs.forEach((f) => f()); };
let tok = 0;
let current: HTMLElement | null = null;
let rate: number | undefined; // undefined: the speed chosen in Display (voice prefs)
let ac: AbortController | null = null;
let seg: AbortController | null = null; // the sentence being spoken
let queue: SpeechItem[] = [];
let pos = 0; // index in queue of the sentence being spoken
let seeked = false;

const reduceMotion = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Speech text of a node, like hub.js sayOf. */
export function sayOf(node: Node): string {
  if (node.nodeType === 3) return node.textContent ?? "";
  if (node.nodeType !== 1) return "";
  const el = node as HTMLElement;
  const cls = el.classList;
  if (cls.contains("code")) return el.dataset.say ? ` ${el.dataset.say}. ` : "";
  if (cls.contains("noread") || cls.contains("lvl") || cls.contains("sr") || /^(BUTTON|SCRIPT|STYLE|TEXTAREA|INPUT|SELECT|SVG|PRE)$/i.test(el.tagName)) return "";
  if (el.getAttribute("aria-hidden") === "true") return "";
  if (el.dataset.say) return /^(SPAN|B|I|EM|STRONG)$/.test(el.tagName) ? ` ${el.dataset.say} ` : ` ${el.dataset.say}. `; // inline maths: no full stop
  if (cls.contains("check")) {
    const q = el.querySelector(".q-prompt") ?? el.querySelector("p");
    return ` Quick check. ${q ? sayOf(q) : ""}. Choose your answer on the screen. `;
  }
  let s = "";
  el.childNodes.forEach((c) => { s += sayOf(c); });
  if (/^(P|H1|H2|H3|H4|LI|DIV|TR|TD|TH|UL|OL|TABLE)$/.test(el.tagName) || el.matches(".cw > b:first-child, .vchip > b")) s += ". ";
  return s;
}

/** hub.js clean: symbols to words, tidy punctuation. */
export function cleanSpeech(t: string): string {
  return t.replace(/≈/g, " about ").replace(/→/g, " to ").replace(/←/g, " becomes ").replace(/−/g, " minus ")
    .replace(/γ/g, " gamma ").replace(/ε/g, " epsilon ").replace(/α/g, " alpha ").replace(/β/g, " beta ").replace(/λ/g, " lambda ")
    .replace(/μ/g, " mu ").replace(/σ/g, " sigma ").replace(/Σ/g, " sum ").replace(/π/g, " pi ").replace(/θ/g, " theta ")
    .replace(/×/g, " times ").replace(/÷/g, " divided by ").replace(/≥/g, " at least ").replace(/≤/g, " at most ")
    .replace(/[✓✗★⚡●…]/g, (c) => (c === "…" ? " and so on " : "")).replace(/[​ ]/g, " ")
    .replace(/\s+/g, " ").replace(/(\s*\.\s*){2,}/g, ". ").replace(/:\s*\./g, ":").replace(/^\s*\.\s*/, "").trim();
}

/** Split into sentence groups of up to ~180 characters (speech engines stall on very long utterances). */
export function speechChunks(t: string): string[] {
  const out: string[] = [];
  t.split(/(?<=[.!?])\s+/).forEach((s) => {
    s = s.trim();
    if (!s || s === ".") return;
    if (out.length && out[out.length - 1].length + s.length < 180) out[out.length - 1] += " " + s;
    else out.push(s);
  });
  return out;
}

const BLOCKS = ".lead, .step, .readable, .quiz > .check";
/** The blocks speakElement reads inside el (el itself when it is one). */
export function readableBlocks(el: HTMLElement): HTMLElement[] {
  if (el.matches(BLOCKS)) return [el];
  return [...el.querySelectorAll<HTMLElement>(BLOCKS)].filter((b) => !b.parentElement?.closest(".step, .readable") && !b.closest(".noread"));
}

export interface SpeechItem { el: HTMLElement | null; text: string }
function highlight(el: HTMLElement | null) {
  if (typeof document !== "undefined") document.querySelectorAll(".reading").forEach((x) => x.classList.remove("reading"));
  if (!el) return;
  if (readHighlight()) el.classList.add("reading");
  // "scroll to follow" (Read Aloud settings) decides whether the page follows the block being read
  if (!voicePrefs().follow) return;
  try {
    el.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "nearest" });
  } catch {
    // jsdom has no scrolling
  }
}

function finish() {
  tok++;
  ac?.abort(); ac = null;
  seg?.abort(); seg = null;
  stopVoice();
  highlight(null);
  current = null;
  queue = [];
  pos = 0;
  set({ speaking: false, paused: false, owner: null, title: "", index: 0, total: 0 });
}

// true when the last say() found no local voice to speak with
function nothingSpoken(): boolean {
  return lastVoiceStats()?.engine === "none" && voiceInfo().needsInstall;
}

// Move to sentence i of the queue: the sentence being spoken is cut off and the loop in play() carries on from i.
// Works for every local engine because it only aborts the current say() and starts a new one.
function seek(i: number) {
  if (!queue.length) return;
  pos = Math.max(0, Math.min(queue.length - 1, i));
  seeked = true;
  seg?.abort();
  stopVoice(); // also resumes a paused player, so a skip while paused plays on
  set({ paused: false, index: pos });
}

function play(items: SpeechItem[], owner: string | null, title: string) {
  finish();
  if (!items.length) return;
  if (!canSpeak()) {
    set({ needsVoice: true });
    return;
  }
  const my = ++tok;
  const ctl = new AbortController();
  ac = ctl;
  queue = items;
  pos = 0;
  seeked = false;
  set({ speaking: true, paused: false, owner, title, needsVoice: false, index: 0, total: items.length });
  (async () => {
    while (my === tok && pos < queue.length) {
      const it = queue[pos];
      if (it.el !== current) {
        current = it.el;
        highlight(it.el);
      }
      if (queue[pos + 1]) prefetchVoice(queue[pos + 1].text, { rate });
      const sc = new AbortController();
      seg = sc;
      ctl.signal.addEventListener("abort", () => sc.abort(), { once: true });
      seeked = false;
      await say(it.text, { signal: sc.signal, rate }).catch(() => {});
      if (my !== tok) return;
      if (seeked) continue; // skipped or re-timed: pos is already where it should be
      if (nothingSpoken()) {
        finish();
        set({ needsVoice: true });
        return;
      }
      pos++;
      if (pos < queue.length) set({ index: pos });
    }
    if (my === tok) finish();
  })().catch(() => {
    if (my === tok) finish();
  });
}

/** Speech items for some blocks, in order. */
export function speechItems(blocks: HTMLElement[]): SpeechItem[] {
  const items: SpeechItem[] = [];
  blocks.forEach((b) => speechChunks(cleanSpeech(sayOf(b))).forEach((text) => items.push({ el: b, text })));
  return items;
}

/** Read the readable blocks inside el aloud. `owner` identifies the button that started it (for its Stop state). */
export function speakElement(el: HTMLElement | null, owner: string | null = null, title = ""): void {
  if (!el) return;
  play(speechItems(readableBlocks(el)), owner, title);
}

/** Read several elements (e.g. this step and the rest of its section). */
export function speakElements(els: HTMLElement[], owner: string | null = null, title = ""): void {
  play(speechItems(els.flatMap(readableBlocks)), owner, title);
}

/** Read plain text aloud. */
export function speakText(text: string, owner: string | null = null): void {
  play(speechChunks(cleanSpeech(text)).map((t) => ({ el: null, text: t })), owner, "");
}

export function stopSpeaking(): void { finish(); }
export function isSpeaking(): boolean { return state.speaking; }
// False only when the voices have been checked and none is installed (before the check, say() waits for it)
export function canSpeak(): boolean { return !voiceInfo().needsInstall; }
// Hide the "Install a voice" prompt a failed read-aloud raised
export function dismissNeedsVoice(): void { set({ needsVoice: false }); }
export function pauseSpeaking(): void { if (state.speaking && !state.paused) { pauseVoice(); set({ paused: true }); } }
export function resumeSpeaking(): void { if (state.paused) { resumeVoice(); set({ paused: false }); } }
/** Override the saved speed for read-aloud (0.5–2); pass 0 to go back to the saved setting. */
export function setSpeechRate(r: number): void { rate = r ? Math.max(0.5, Math.min(2, r)) : undefined; }
/** Change the read-aloud speed (saved with the voice settings, clamped by lib/voice). A sentence being spoken restarts at the new speed. */
export function setRate(r: number): void {
  rate = undefined;
  setVoicePrefs({ rate: r });
  if (state.speaking) seek(pos);
}
/** Move n sentences (negative: back, 0 or more: forward) in the text being read; past the end it stops. No-op when nothing is read. */
export function skip(n: number): void {
  if (!state.speaking) return;
  if (pos + n >= queue.length) { finish(); return; }
  seek(pos + n);
}

export function subscribeSpeech(fn: () => void): () => void { subs.add(fn); return () => { subs.delete(fn); }; }
export function getSpeechState(): SpeechState { return state; }
const SERVER: SpeechState = { speaking: false, paused: false, owner: null, title: "", needsVoice: false, index: 0, total: 0 };
/** React hook: the current read-aloud state (re-renders when speech starts, pauses or stops). */
export function useSpeech(): SpeechState { return useSyncExternalStore(subscribeSpeech, getSpeechState, () => SERVER); }

if (typeof window !== "undefined") window.addEventListener("pagehide", () => stopVoice());
