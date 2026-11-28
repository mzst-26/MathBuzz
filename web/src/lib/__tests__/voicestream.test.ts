// The voice stream protocol: frames read from a fetch body by readFrames and the httpServerTTS client (split from voice.test.ts).
import { describe, expect, it } from "vitest";
import { httpServerTTS, readFrames } from "../voice";

const enc = new TextEncoder();
function frameBytes(kind: string, payload: Uint8Array): Uint8Array {
  const out = new Uint8Array(5 + payload.length);
  out[0] = kind.charCodeAt(0);
  new DataView(out.buffer).setUint32(1, payload.length, true);
  out.set(payload, 5);
  return out;
}
const jf = (k: string, o: object) => frameBytes(k, enc.encode(JSON.stringify(o)));
function pcmBytes(vals: number[]): Uint8Array {
  const b = new Uint8Array(vals.length * 2);
  const dv = new DataView(b.buffer);
  vals.forEach((x, i) => dv.setInt16(i * 2, x, true));
  return b;
}
const HEAD = { format: "pcm16le", channels: 1, sample_rate: 24000, engine: "phonon", voice: "Maeve", loaded_now: true, load_ms: 900 };

/** A Response whose body emits the given bytes in awkward pieces; `wait` holds the rest until release(). */
function streamResponse(parts: Uint8Array[], o: { wait?: number } = {}) {
  let release: () => void = () => {};
  const gate = new Promise<void>((r) => { release = r; });
  let cancelled = false;
  const all = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let off = 0; for (const p of parts) { all.set(p, off); off += p.length; }
  const cut = o.wait ?? all.length;
  const body = new ReadableStream<Uint8Array>({
    async start(c) {
      for (let i = 0; i < cut; i += 3) c.enqueue(all.slice(i, Math.min(cut, i + 3))); // 3-byte pieces: frames split anywhere
      if (cut < all.length) { await gate; if (!cancelled) c.enqueue(all.slice(cut)); }
      if (!cancelled) c.close();
    },
    cancel() { cancelled = true; },
  });
  return { res: new Response(body, { status: 200, headers: { "content-type": "application/octet-stream" } }), release, cancelled: () => cancelled };
}

describe("httpServerTTS", () => {
  it("parses the header, yields audio as it arrives and ends on E", async () => {
    const parts = [jf("H", HEAD), frameBytes("A", pcmBytes([16384, -32768])), jf("S", { i: 0 }), frameBytes("A", pcmBytes([0])), jf("E", { ms: 5 })];
    const headLen = parts[0].length + parts[1].length;
    const r = streamResponse(parts, { wait: headLen });
    const calls: [string, RequestInit][] = [];
    const tts = httpServerTTS(async (url, init) => { calls.push([String(url), init!]); return r.res; }, () => "tok");
    const ac = new AbortController();
    const s = await tts.open({ text: "Hi.", engine: "phonon", voice: "Maeve", speed: 1, client: "c", group: "g" }, ac.signal);
    expect(s).toMatchObject({ sampleRate: 24000, loadedNow: true, loadMs: 900 });
    const it = s.chunks[Symbol.asyncIterator]();
    const first = await it.next();                            // before the rest of the stream has been sent
    expect(Array.from(first.value as Float32Array)).toEqual([0.5, -1]);
    r.release();
    expect(Array.from((await it.next()).value as Float32Array)).toEqual([0]);
    expect((await it.next()).done).toBe(true);
    const [url, init] = calls[0];
    expect(url).toBe("/api/tts");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>)["x-la-token"]).toBe("tok");
    expect(JSON.parse(String(init.body))).toEqual({ text: "Hi.", engine: "phonon", voice: "Maeve", speed: 1, client: "c", group: "g" });
    expect(init.signal).toBe(ac.signal);
  });

  it("turns server errors into failures the controller falls back from", async () => {
    const err = httpServerTTS(async () => new Response(JSON.stringify({ detail: "Phonon is not installed." }), { status: 409 }));
    await expect(err.open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal)).rejects.toThrow("Phonon is not installed.");
    const early = httpServerTTS(async () => streamResponse([jf("X", { detail: "checksum differs" })]).res);
    await expect(early.open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal)).rejects.toThrow("checksum differs");
    const mid = httpServerTTS(async () => streamResponse([jf("H", HEAD), frameBytes("A", pcmBytes([1])), jf("X", { detail: "crashed" })]).res);
    const s = await mid.open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal);
    const it = s.chunks[Symbol.asyncIterator]();
    await it.next();
    await expect(it.next()).rejects.toThrow("crashed");
    const cut = httpServerTTS(async () => streamResponse([jf("H", HEAD), frameBytes("A", pcmBytes([1]))]).res);
    const s2 = await cut.open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal);
    const it2 = s2.chunks[Symbol.asyncIterator]();
    await it2.next();
    await expect(it2.next()).rejects.toThrow("ended early");
    const bad = httpServerTTS(async () => streamResponse([jf("H", { ...HEAD, format: "mp3" })]).res);
    await expect(bad.open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal)).rejects.toThrow("unknown audio format");
  });

  it("leaving early cancels the download (so the server stops), and refuses absurd frames", async () => {
    const parts = [jf("H", HEAD), frameBytes("A", pcmBytes([1])), frameBytes("A", pcmBytes([2]))];
    const r = streamResponse(parts, { wait: parts[0].length + parts[1].length });
    const s = await httpServerTTS(async () => r.res).open({ text: "x", engine: "phonon", voice: "", speed: 1, client: "c", group: "g" }, new AbortController().signal);
    const it = s.chunks[Symbol.asyncIterator]();
    await it.next();
    await it.return?.(undefined);
    expect(r.cancelled()).toBe(true);
    const huge = new Uint8Array(5); huge[0] = 65; new DataView(huge.buffer).setUint32(1, 64 << 20, true);
    const frames = readFrames(new Response(huge).body!);
    await expect(frames.next()).rejects.toThrow("too large");
  });
});
