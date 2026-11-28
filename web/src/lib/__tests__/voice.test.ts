import { describe, expect, it, vi } from "vitest";
import { createVoice, sentences, type Installed, type NeuralEngine, type Player, type VoiceDeps } from "../voice";

const tick = () => new Promise((r) => setTimeout(r, 0));

/** A fake Kokoro: synth resolves when release(i) is called (or at once with auto), records calls. */
function fakeNeural(o: { failLoad?: string; failOn?: number; auto?: boolean } = {}) {
  const log: string[] = [];
  const waiting: { text: string; resolve: (a: Float32Array) => void; reject: (e: Error) => void }[] = [];
  let loaded = false;
  let n = 0;
  const eng: NeuralEngine & { log: string[]; release: (k?: number) => void; waiting: typeof waiting; unloads: number; cancels: number } = {
    log, waiting, unloads: 0, cancels: 0,
    loaded: () => loaded,
    async load() { log.push("load"); if (o.failLoad) throw new Error(o.failLoad); loaded = true; return "wasm (1 thread)"; },
    synth(text) {
      const i = n++;
      log.push(`synth:${text}`);
      if (o.failOn === i) return Promise.reject(new Error("model crashed"));
      return new Promise<Float32Array>((resolve, reject) => {
        const job = { text, resolve: (a: Float32Array) => { log.push(`done:${text}`); resolve(a); }, reject };
        if (o.auto) queueMicrotask(() => job.resolve(new Float32Array(2400).fill(0.1)));
        else waiting.push(job);
      });
    },
    release(k = 0) { const j = waiting.splice(k, 1)[0]; j?.resolve(new Float32Array(2400).fill(0.1)); },
    cancel() { eng.cancels++; for (const j of waiting.splice(0)) j.reject(new Error("cancelled")); },
    unload() { eng.unloads++; loaded = false; for (const j of waiting.splice(0)) j.reject(new Error("cancelled")); },
  };
  return eng;
}

function fakePlayer(log: string[], hold = false) {
  const playing: (() => void)[] = [];
  const p: Player & { finish: () => void; samples: number } = {
    samples: 0,
    prime() {},
    play(pcm, signal) {
      log.push(`play:${pcm.length}`);
      p.samples += pcm.length;
      return new Promise<void>((resolve) => {
        const end = () => resolve();
        signal.addEventListener("abort", end, { once: true });
        if (hold) playing.push(end); else setTimeout(end, 0);
      });
    },
    stream(sr, signal) {
      log.push(`stream:${sr}`);
      return {
        push(pcm) { log.push(`chunk:${pcm.length}`); p.samples += pcm.length; },
        end() {
          log.push("end");
          return new Promise<void>((resolve) => {
            signal.addEventListener("abort", () => resolve(), { once: true });
            if (hold) playing.push(resolve); else setTimeout(resolve, 0);
          });
        },
      };
    },
    finish() { playing.shift()?.(); },
    pause() { log.push("pause"); }, resume() {}, close() { log.push("close"); },
  };
  return p;
}

const INSTALLED: Installed = { installed: true, voices: ["bf_emma", "bm_george"], detail: "" };

function setup(o: Partial<Omit<VoiceDeps, "neural">> & { neural?: ReturnType<typeof fakeNeural>; hold?: boolean } = {}) {
  const { neural: given, hold, ...over } = o;
  const log: string[] = [];
  const neural = given ?? fakeNeural({ auto: true });
  const store = new Map<string, string>();
  const deps: VoiceDeps = {
    neural: () => neural,
    player: fakePlayer(log, hold),
    probe: async () => INSTALLED,
    storage: { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => { store.set(k, v); } },
    ...over,
  };
  return { v: createVoice(deps), log, neural, store, deps };
}

describe("sentences", () => {
  it("splits on sentence ends, keeps abbreviations and decimals together", () => {
    expect(sentences("The reward is 0.9 here. Then gamma, e.g. 0.5, shrinks it! Done?")).toEqual(["The reward is 0.9 here.", "Then gamma, e.g. 0.5, shrinks it!", "Done?"]);
    expect(sentences("Dr. Aly said so. It works.")).toEqual(["Dr. Aly said so.", "It works."]);
    expect(sentences("  ")).toEqual([]);
    expect(sentences("lower case. after a stop stays")).toEqual(["lower case. after a stop stays"]);
  });
  it("breaks very long sentences at clause boundaries, never over the limit", () => {
    const long = Array.from({ length: 30 }, (_, i) => `clause number ${i}`).join(", ") + ".";
    const out = sentences(long, 120);
    expect(out.length).toBeGreaterThan(3);
    expect(Math.max(...out.map((s) => s.length))).toBeLessThanOrEqual(120);
    expect(out.join(" ").replace(/\s+/g, " ")).toBe(long);
  });
});

describe("voice controller", () => {
  it("streams: the first sentence plays while later ones are still being synthesised", async () => {
    const neural = fakeNeural();
    const { v, log } = setup({ neural });
    const p = v.say("One here. Two here. Three here.");
    await tick(); await tick();
    // the first two sentences are queued at once (one ahead); the third waits
    expect(neural.log.filter((l) => l.startsWith("synth:"))).toEqual(["synth:One here.", "synth:Two here."]);
    neural.release(0);
    await tick(); await tick();
    expect(log).toContain("play:2400");              // first sentence playing…
    expect(neural.log).toContain("synth:Three here."); // …and the third requested behind it
    expect(neural.log).not.toContain("done:Two here.");
    neural.release(0); await tick(); await tick();
    neural.release(0);
    await p;
    expect(log.filter((l) => l.startsWith("play:"))).toHaveLength(3);
    expect(v.stats()).toMatchObject({ engine: "kokoro", chunks: 3, samples: 7200 });
    expect(v.info()).toMatchObject({ engine: "kokoro", ready: true, voice: "bf_emma" });
  });

  it("stop() ends playback at once and drops queued sentences", async () => {
    const neural = fakeNeural({ auto: true });
    const { v, log } = setup({ neural, hold: true });
    const p = v.say("One here. Two here. Three here.");
    for (let i = 0; i < 6; i++) await tick();
    expect(log.filter((l) => l.startsWith("play:"))).toHaveLength(1);
    v.stop();
    await p; // resolves (does not hang or reject)
    for (let i = 0; i < 4; i++) await tick();
    expect(log.filter((l) => l.startsWith("play:"))).toHaveLength(1);
    expect(neural.cancels).toBeGreaterThan(0);
  });

  it("an AbortSignal stops it too", async () => {
    const { v, log } = setup({ hold: true });
    const ac = new AbortController();
    const p = v.say("One here. Two here.", { signal: ac.signal });
    for (let i = 0; i < 6; i++) await tick();
    ac.abort();
    await p;
    expect(log.filter((l) => l.startsWith("play:"))).toHaveLength(1);
  });

  it("a new say() stops the previous one but keeps prefetched audio", async () => {
    const neural = fakeNeural({ auto: true });
    const { v, log } = setup({ neural, hold: true });
    const a = v.say("First call here. More of it.");
    for (let i = 0; i < 6; i++) await tick();
    const b = v.say("Second call.");
    await a;
    for (let i = 0; i < 6; i++) await tick();
    (v as unknown as { stop: () => void }).stop();
    await b;
    expect(neural.log).toContain("synth:Second call.");
    expect(log.filter((l) => l.startsWith("play:"))).toHaveLength(2);
  });

  it("never uses browser speech: a model that fails to load with no other voice says nothing and asks for an install", async () => {
    const neural = fakeNeural({ failLoad: "voice model not installed (HTTP 404)" });
    const { v, log } = setup({ neural });
    await v.say("One here. Two here.");
    expect(log).toEqual([]);
    expect(v.info().engine).toBe("none");
    expect(v.info().needsInstall).toBe(true);
    expect(v.info().detail).toMatch(/HTTP 404/);
    expect(v.stats()?.engine).toBe("none");
    await v.say("Again.");
    expect(neural.log.filter((l) => l === "load")).toHaveLength(1); // not retried every time
    v.setPrefs({ engine: "natural" }); // choosing it again retries
    expect(v.info().engine).toBe("kokoro");
  });

  it("a failure mid-way with no other voice stops after what was spoken", async () => {
    const neural = fakeNeural({ auto: true, failOn: 1 });
    const { v, log } = setup({ neural });
    await v.say("One here. Two here. Three here.");
    expect(log).toEqual(["play:2400"]);
    expect(v.info().needsInstall).toBe(true);
  });

  it("times out a stuck model and gives up on it", async () => {
    // never resolves
    const neural = fakeNeural();
    const { v, log } = setup({ neural, chunkTimeoutMs: 5 });
    await v.say("Stuck here.");
    expect(log).toEqual([]);
    expect(v.info().detail).toMatch(/longer than/);
  });

  it("with no voice installed nothing is spoken and the install card is asked for; the old browser choice means auto", async () => {
    const a = setup({ probe: async () => ({ installed: false, voices: [], detail: "Kokoro not installed." }) });
    await a.v.say("Hello there.");
    expect(a.log).toEqual([]);
    expect(a.neural.log).toEqual([]);
    expect(a.v.info()).toMatchObject({ engine: "none", needsInstall: true, ready: false });
    expect(a.v.info().detail).toMatch(/No voice is installed/);

    const b = setup();
    b.v.setPrefs({ engine: "system" });
    expect(b.v.prefs().engine).toBe("auto");
    await b.v.say("Hello there.");
    expect(b.neural.log).toContain("synth:Hello there.");
  });

  it("remembers voice and speed, clamps the speed, and passes them to the model", async () => {
    const seen: [string, number][] = [];
    const neural = fakeNeural({ auto: true });
    const synth = neural.synth.bind(neural);
    neural.synth = (t, voice, speed) => { seen.push([voice, speed]); return synth(t, voice, speed); };
    const { v, store, deps } = setup({ neural });
    v.setPrefs({ voice: "bm_george", rate: 9 });
    expect(v.prefs()).toEqual({ v: 3, engine: "auto", voices: { kokoro: "bm_george" }, rate: 1.6, follow: true });
    await v.say("Hi there.");
    expect(seen[0]).toEqual(["bm_george", 1.6]);
    expect(JSON.parse(store.get("la:voice")!)).toMatchObject({ v: 3, voices: { kokoro: "bm_george" }, rate: 1.6, follow: true });
    const again = createVoice({ ...deps });
    expect(again.prefs().voices.kokoro).toBe("bm_george");
    await v.say("Override.", { voice: "not-a-voice-file", rate: 0.8 });
    expect(seen[seen.length - 1]).toEqual(["bf_emma", 0.8]); // unknown voice → the British default
  });

  it("unloads the model after it has been idle", async () => {
    vi.useFakeTimers();
    try {
      const neural = fakeNeural({ auto: true });
      const { v, log } = setup({ neural, idleMs: 1000 });
      const p = v.say("Short.");
      await vi.advanceTimersByTimeAsync(10);
      await p;
      expect(neural.loaded()).toBe(true);
      await vi.advanceTimersByTimeAsync(900);
      expect(neural.unloads).toBe(0);
      await vi.advanceTimersByTimeAsync(200);
      expect(neural.unloads).toBe(1);
      expect(log).toContain("close");
      expect(v.info().ready).toBe(false); // loads again on next use
    } finally { vi.useRealTimers(); }
  });

  it("speaks nothing for empty text and never throws without any speech output", async () => {
    const { v, log } = setup({ probe: async () => ({ installed: false, voices: [], detail: "x" }) });
    await v.say("   ");
    await v.say("Hello.");
    expect(log).toEqual([]);
    expect(v.info().engine).toBe("none");
  });
});

describe("firstShort", () => {
  it("splits a long first sentence at a clause boundary so speech starts sooner", async () => {
    const { firstShort } = await import("../voice");
    const long = "The discounted return adds every future reward, each one multiplied by gamma to the power of its delay, so far rewards count less.";
    const out = firstShort([long, "Next."]);
    expect(out.length).toBe(3);
    expect(out[0].length).toBeLessThanOrEqual(90);
    expect(out.slice(0, 2).join(" ")).toBe(long);
    expect(firstShort(["Short one.", "Two."])).toEqual(["Short one.", "Two."]);
    expect(firstShort(["x".repeat(120)])).toEqual(["x".repeat(120)]); // no boundary: unchanged
  });
});

/* ------------------------------------------------------------------------------- server voices (Phonon) */
import { migratePrefs, parseEngines, type ServerRequest, type ServerStream, type ServerTTS } from "../voice";

const PHONON = {
  id: "phonon" as const, label: "Phonon", blurb: "most natural", installed: true, detail: "Phonon 31m, runs on this computer.",
  install: "./start --get-voice phonon", size: "about 70 MB", licence: "Apache-2.0", quality: "most natural", default_voice: "Maeve",
  voices: [{ id: "Maeve", label: "Maeve (UK, female)", accent: "UK", gender: "female" }, { id: "Easton", label: "Easton (US, male)", accent: "US", gender: "male" }],
};
const POCKET = { ...PHONON, id: "pocket" as const, label: "Pocket TTS", default_voice: "anna", voices: [{ id: "anna", label: "anna (UK, female)", accent: "UK", gender: "female" }] };
const KITTEN = { ...PHONON, id: "kitten" as const, label: "Kitten TTS", default_voice: "Bella", voices: [{ id: "Bella", label: "Bella (US, female)", accent: "US", gender: "female" }] };
const PIPER = { ...PHONON, id: "piper" as const, label: "Piper", default_voice: "en_GB-cori-medium", voices: [{ id: "en_GB-cori-medium", label: "Cori (UK, female)", accent: "UK", gender: "female" }] };
const ALL: Installed = { installed: true, voices: ["bf_emma", "bm_george"], detail: "", engines: [PHONON, POCKET] };

/** A fake backend: each open() streams `chunks` chunks of 480 samples; with hold, a chunk comes when feed() is called. */
function fakeServer(o: { hold?: boolean; failOpen?: number; failMid?: number; chunks?: number } = {}) {
  const reqs: ServerRequest[] = [];
  const signals: AbortSignal[] = [];
  const feeders: (() => void)[] = [];
  let credits = 0; // a feed() before anyone waits is kept for the next chunk
  let n = 0;
  const srv: ServerTTS & { reqs: ServerRequest[]; signals: AbortSignal[]; feed: () => void } = {
    reqs, signals, feed() { const f = feeders.shift(); if (f) f(); else credits++; },
    async open(req, signal) {
      const i = n++;
      reqs.push(req); signals.push(signal);
      if (o.failOpen === i) throw new Error("Phonon could not load its model (test)");
      async function* chunks() {
        for (let k = 0; k < (o.chunks ?? 2); k++) {
          if (o.hold && credits > 0) credits--;
          else if (o.hold) await new Promise<void>((resolve, reject) => { feeders.push(resolve); signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")), { once: true }); });
          if (signal.aborted) throw new DOMException("aborted", "AbortError");
          if (o.failMid === i && k === 1) throw new Error("model crashed mid-way");
          yield new Float32Array(480).fill(0.2);
        }
      }
      const s: ServerStream = { sampleRate: 24000, loadedNow: i === 0, loadMs: i === 0 ? 1200 : null, chunks: chunks() };
      return s;
    },
  };
  return srv;
}

function setupServer(o: { server?: ReturnType<typeof fakeServer>; probe?: () => Promise<Installed>; hold?: boolean; neural?: ReturnType<typeof fakeNeural>; stored?: string } = {}) {
  const server = o.server ?? fakeServer();
  const r = setup({ probe: o.probe ?? (async () => ALL), hold: o.hold, neural: o.neural });
  if (o.stored) r.store.set("la:voice", o.stored);
  const v = createVoice({ ...r.deps, server, clientId: "page-1" });
  return { ...r, v, server };
}

describe("server voices", () => {
  it("auto picks Phonon, starts playback on the first chunk and asks for the next sentence while one plays", async () => {
    const server = fakeServer({ hold: true });
    const { v, log } = setupServer({ server });
    const p = v.say("One here. Two here.", { rate: 1.15 });
    for (let i = 0; i < 6; i++) await tick();
    expect(server.reqs.map((r) => r.text)).toEqual(["One here.", "Two here."]); // the second is requested at once
    expect(log).toEqual(["stream:24000"]);
    server.feed(); for (let i = 0; i < 4; i++) await tick();
    expect(log).toEqual(["stream:24000", "chunk:480"]);  // heard before the sentence has finished arriving
    server.feed(); for (let i = 0; i < 4; i++) await tick();
    expect(log).toContain("end");
    for (let i = 0; i < 6; i++) { server.feed(); await tick(); await tick(); }
    await p;
    expect(log.filter((l) => l.startsWith("chunk:"))).toHaveLength(4);
    const r0 = server.reqs[0];
    expect(r0).toMatchObject({ engine: "phonon", voice: "Maeve", speed: 1.15, client: "page-1" });
    expect(server.reqs[1].group).toBe(r0.group);          // one say() = one group (the server keeps both)
    expect(v.stats()).toMatchObject({ engine: "phonon", chunks: 2, samples: 1920, loadedNow: true, loadMs: 1200 });
    expect(v.info()).toMatchObject({ engine: "phonon", voice: "Maeve", ready: true });
    await v.say("Again.");
    expect(server.reqs[2].group).not.toBe(r0.group);      // a new say() is a new group: the server drops the old
  });

  it("stop() aborts the request and the playback; an abort is not a failure", async () => {
    const server = fakeServer({ hold: true });
    const { v } = setupServer({ server });
    const p = v.say("One here. Two here.");
    for (let i = 0; i < 4; i++) await tick();
    server.feed(); for (let i = 0; i < 4; i++) await tick();
    v.stop();
    await p;
    expect(server.signals.every((s) => s.aborted)).toBe(true);
    expect(v.info().engine).toBe("phonon");
  });

  it("aborts each request it gives up on: a start that times out, a stalled sentence, and the next one queued", async () => {
    const signals: AbortSignal[] = [];
    const never: ServerTTS = { open: (_req, signal) => { signals.push(signal); return new Promise<ServerStream>(() => {}); } };
    const timers: (() => void)[] = [];
    const onlyPhonon = async (): Promise<Installed> => ({ ...ALL, engines: [PHONON] });
    const r = setup({ probe: onlyPhonon });
    const v = createVoice({ ...r.deps, server: never, clientId: "page-1", loadTimeoutMs: 5,
      setTimer: (f) => { timers.push(f); return timers.length; }, clearTimer: () => {} });
    const p = v.say("One here. Two here.");
    for (let i = 0; i < 6; i++) await tick();
    expect(signals).toHaveLength(1);
    timers.shift()!();                                      // the load timeout fires
    await p;
    expect(signals[0].aborted).toBe(true);                  // the hanging fetch is aborted, not left open
    expect(v.info().engine).toBe("kokoro");                 // and the next engine says the rest

    const server = fakeServer({ hold: true });
    const t2: (() => void)[] = [];
    const r2 = setup({ probe: onlyPhonon });
    const v2 = createVoice({ ...r2.deps, server, clientId: "page-2", chunkTimeoutMs: 5,
      setTimer: (f) => { t2.push(f); return t2.length; }, clearTimer: () => {} });
    const p2 = v2.say("One here. Two here.");
    for (let i = 0; i < 6; i++) await tick();
    expect(server.reqs).toHaveLength(2);                    // the second sentence is already requested
    t2.filter((_, k) => k > 0).forEach((f) => f());         // every chunk wait times out (not the load timers)
    t2.length = 0;
    await p2;
    expect(server.signals.every((s) => s.aborted)).toBe(true);
  });

  it("falls back Phonon, Kokoro, Kitten in that order, saying only what is left", async () => {
    const onlyPhonon = async (): Promise<Installed> => ({ ...ALL, engines: [PHONON] }); // (auto would try Pocket next)
    const a = setupServer({ server: fakeServer({ failOpen: 1 }), probe: onlyPhonon }); // sentence 2 fails to start
    await a.v.say("One here. Two here. Three here.");
    expect(a.log.filter((l) => !l.startsWith("end") && !l.startsWith("stream"))).toEqual(["chunk:480", "chunk:480", "play:2400", "play:2400"]);
    expect(a.neural.log.filter((l) => l.startsWith("synth:"))).toEqual(["synth:Two here.", "synth:Three here."]);
    expect(a.v.info().engine).toBe("kokoro");
    expect(a.v.info().detail).toMatch(/Phonon unavailable \(Phonon could not load/);
    await a.v.say("Later.");
    expect(a.server.reqs).toHaveLength(2);                  // not retried every time…
    a.v.setPrefs({ engine: "phonon" });                      // …until the student picks it again
    expect(a.v.info().engine).toBe("phonon");

    const phononKitten = async (): Promise<Installed> => ({ ...ALL, engines: [PHONON, KITTEN] });
    const b = setupServer({ server: fakeServer({ failMid: 0 }), neural: fakeNeural({ failLoad: "no WebGPU" }), probe: phononKitten });
    await b.v.say("One here. Two here.");
    expect(b.server.reqs.map((r) => [r.engine, r.text])).toEqual([["phonon", "One here."], ["phonon", "Two here."], ["kitten", "One here."], ["kitten", "Two here."]]);
    expect(b.v.info().engine).toBe("kitten");
    expect(b.v.info().detail).toMatch(/Phonon unavailable \(model crashed.*Kokoro unavailable \(no WebGPU/);
  });

  it("uses the chosen engine and voice, Kitten and Piper included", async () => {
    const a = setupServer();
    a.v.setPrefs({ engine: "pocket" });
    await a.v.say("Hi there.");
    expect(a.server.reqs[0]).toMatchObject({ engine: "pocket", voice: "anna" });
    a.v.setPrefs({ engine: "phonon", voice: "Easton" });     // a Phonon voice id goes to Phonon
    expect(a.v.prefs().voices).toEqual({ phonon: "Easton" });
    await a.v.say("Hi again.");
    expect(a.server.reqs[1]).toMatchObject({ engine: "phonon", voice: "Easton" });
    a.v.setPrefs({ engine: "kokoro" });
    await a.v.say("Kokoro now.");
    expect(a.server.reqs).toHaveLength(2);
    expect(a.neural.log).toContain("synth:Kokoro now.");
    expect(a.v.voices()).toEqual(["bf_emma", "bm_george"]);
    expect(a.v.engines().map((e) => [e.id, e.installed])).toEqual([["phonon", true], ["pocket", true], ["kokoro", true]]);
    const c = setupServer({ probe: async () => ({ ...ALL, engines: [PHONON, KITTEN, PIPER] }) });
    c.v.setPrefs({ engine: "piper" });
    await c.v.say("Piper now.");
    expect(c.server.reqs[0]).toMatchObject({ engine: "piper", voice: "en_GB-cori-medium" });
    c.v.setPrefs({ engine: "kitten", voice: "Bella" });
    expect(c.v.prefs().voices).toMatchObject({ kitten: "Bella" });
    await c.v.say("Kitten now.");
    expect(c.server.reqs[1]).toMatchObject({ engine: "kitten", voice: "Bella" });
    expect(c.v.engines().map((e) => e.id)).toEqual(["phonon", "kokoro", "kitten", "piper"]);
    // Phonon chosen but not installed: Kokoro speaks and the reason is shown
    const b = setupServer({ probe: async () => ({ ...ALL, engines: [{ ...PHONON, installed: false, voices: [], detail: "Phonon is not installed. In Terminal: ./start --get-voice phonon" }] }) });
    b.v.setPrefs({ engine: "phonon" });
    await b.v.say("Hello.");
    expect(b.server.reqs).toHaveLength(0);
    expect(b.v.info()).toMatchObject({ engine: "kokoro" });
    expect(b.v.info().detail).toMatch(/--get-voice phonon/);
  });

  it("migrates the old saved prefs and ignores bad values", () => {
    expect(migratePrefs({ engine: "natural", voice: "bm_george", rate: 1.15 })).toEqual({ v: 3, engine: "auto", voices: { kokoro: "bm_george" }, rate: 1.15, follow: true });
    // the browser voice is gone: a saved "system" choice becomes auto
    expect(migratePrefs({ engine: "system", voice: "x", rate: 99 })).toEqual({ v: 3, engine: "auto", voices: {}, rate: 1.6, follow: true });
    expect(migratePrefs({ v: 2, engine: "pocket", voices: { phonon: "Maeve", pocket: "../x", kokoro: "Maeve" }, rate: 0.9 }))
      .toEqual({ v: 3, engine: "pocket", voices: { phonon: "Maeve" }, rate: 0.9, follow: true });
    expect(migratePrefs({ v: 3, engine: "piper", voices: { piper: "en_GB-cori-medium", kitten: "Bella" }, rate: 1, follow: false }))
      .toEqual({ v: 3, engine: "piper", voices: { piper: "en_GB-cori-medium", kitten: "Bella" }, rate: 1, follow: false });
    expect(migratePrefs("nonsense")).toEqual({ v: 3, engine: "auto", voices: {}, rate: 1, follow: true });
    const { v } = setupServer({ stored: JSON.stringify({ engine: "auto", voice: "bm_george", rate: 0.8 }) });
    expect(v.prefs()).toEqual({ v: 3, engine: "auto", voices: { kokoro: "bm_george" }, rate: 0.8, follow: true });
    v.setPrefs({ follow: false });
    expect(v.prefs().follow).toBe(false);
  });

  it("keeps only well-formed engine entries from the server", () => {
    const out = parseEngines([PHONON, { id: "espeak" }, { id: "system" }, { ...POCKET, voices: [{ id: "<img>" }, { id: "anna", label: 5 }] }, null, KITTEN, PIPER]);
    expect(out.map((e) => e.id)).toEqual(["phonon", "pocket", "kitten", "piper"]);
    expect(out[0].quality).toBe("most natural");
    expect(out[1].voices).toEqual([{ id: "anna", label: "anna", accent: "", gender: "" }]);
    expect(parseEngines("x")).toEqual([]);
  });
});

/* --------------------------------------------------------------------------- the /api/tts stream client */
