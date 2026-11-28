// The live player: scenes are drawn in the browser by the kit's SceneView from the stored recipe slots, the spoken
// line of each beat is read by the app's voice (lib/voice.ts: a local voice; with none installed the captions carry the line), and the
// picture moves to the next beat when its line has been spoken. Captions on by default. Markup and classes are the
// Study Hub's player (hub.css .vp-*, .vt-*), so presets and dark mode apply.
// Keys (when the player has focus): Space or K play/pause, ←/→ previous/next scene, C captions.
import { useEffect, useMemo, useRef, useState } from "react";
import { SceneView, ensureArt } from "../kit";
import { say as voiceSay } from "../lib/voice";
import { RATES, SceneClock, type ClockSnap, type SayFn } from "./clock";
import type { PlayScene } from "./scenes";
import { openReadAloudSettings } from "../readaloud";
import { GearIcon } from "../readaloud/icons";

export interface PlayerProps {
  videoKey: string;              // a new key loads a new video; the same key with new scenes = progressive update
  scenes: PlayScene[];
  hook: string;
  takeaways: string[];
  complete: boolean;             // false while later scenes are still being made
  title: string;
  kicker?: string;
  startScene?: number | null;    // open at this scene (an edit: the scene that changed)
  say?: SayFn;
  onScene?: (scene: number) => void;
  hold?: boolean;                // true pauses playback (e.g. while the "Something's unclear" form is open)
}

const CC_KEY = "la:video:cc", RATE_KEY = "la:video:rate";
const store = {
  get: (k: string, d: string) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
  set: (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};
const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

export function Player({ videoKey, scenes, hook, takeaways, complete, title, kicker, startScene, say, onScene, hold }: PlayerProps) {
  const [snap, setSnap] = useState<ClockSnap | null>(null);
  const [cc, setCc] = useState(() => store.get(CC_KEY, "1") !== "0");
  const sayRef = useRef<SayFn>(say ?? ((t, o) => voiceSay(t, o)));
  const clock = useMemo(() => new SceneClock((t, o) => sayRef.current(t, o), setSnap), []);
  const loaded = useRef("");
  const root = useRef<HTMLDivElement>(null);
  const ready = scenes.filter((s) => s.status !== "failed");
  // the picture library is a lazy chunk: a scene is shown only once it has loaded (until then "Drawing…"),
  // so the first frame of a scene is never blank
  const [kitReady, setKitReady] = useState(false);
  useEffect(() => {
    let alive = true;
    ensureArt().catch(() => null).then(() => { if (alive) setKitReady(true); });
    return () => { alive = false; };
  }, []);

  useEffect(() => () => clock.destroy(), [clock]);
  useEffect(() => { if (hold) clock.pause(); }, [hold, clock]);
  useEffect(() => {
    if (loaded.current !== videoKey) {
      loaded.current = videoKey;
      clock.load(scenes, hook, takeaways, complete, startScene ?? undefined);
      const r = Number(store.get(RATE_KEY, "1"));
      if (RATES.includes(r)) clock.setRate(r);
    } else clock.update(scenes, complete);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [videoKey, scenes, complete]);

  const cue = snap?.cue ?? null;
  const scene = cue && cue.kind === "beat" ? scenes.find((s) => s.index === cue.scene) ?? null : null;
  useEffect(() => { if (cue && cue.kind === "beat") onScene?.(cue.scene); }, [cue?.scene]); // eslint-disable-line react-hooks/exhaustive-deps

  const pos = ready.findIndex((s) => s.index === scene?.index);
  const n = ready.length;
  const progress = snap && snap.cues ? Math.min(1, (snap.pos + (snap.ended ? 0 : 0.5)) / snap.cues) : 0;
  const pendingNo = cue?.pending ? pos + 1 : 0;

  const toggleCc = () => { setCc((v) => { store.set(CC_KEY, v ? "0" : "1"); return !v; }); };
  const setRate = (r: number) => { store.set(RATE_KEY, String(r)); clock.setRate(r); };
  const onKey = (e: React.KeyboardEvent) => {
    const tag = (e.target as HTMLElement).tagName;
    if (tag === "SELECT" || tag === "TEXTAREA" || tag === "INPUT") return;
    if ((e.key === " " && e.target === root.current) || e.key === "k" || e.key === "K") { e.preventDefault(); clock.toggle(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); clock.next(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); clock.prev(); }
    else if (e.key === "c" || e.key === "C") { e.preventDefault(); toggleCc(); }
  };

  let stage: React.ReactNode;
  if (!cue || cue.kind === "intro") {
    stage = (
      <div className="vp-scene"><div className="vt vt-title vt-in">
        {kicker ? <p className="vt-kick">{kicker}</p> : null}
        <p className="vt-big">{title}</p>
        <span className="vt-rule on" aria-hidden="true" />
        {hook ? <p className="vt-hook">{hook}</p> : null}
      </div></div>
    );
  } else if (cue.kind === "outro") {
    stage = (
      <div className="vp-scene"><div className="vt vt-in">
        <p className="vt-h2">Remember</p>
        <ul className="vt-cards vt-pts">{takeaways.map((t, i) => <li key={i} className="vx on"><span className="vt-n">{i + 1}</span><span>{t}</span></li>)}</ul>
      </div></div>
    );
  } else if (scene?.spec && !cue.pending) {
    stage = (
      <div className="vp-scene"><div className="vt" key={scene.index}>
        <p className="vt-h2">{scene.title}</p>
        <div className="vt-dg">{kitReady
          ? <SceneView spec={scene.spec} beat={Math.max(0, cue.beat)} animate={!reduced()} label={`${scene.title}, part ${cue.beat + 1}`} />
          : <p className="vp-drawing" role="status">Drawing…</p>}</div>
      </div></div>
    );
  } else {
    stage = <div className="vp-scene"><div className="vt vt-title"><p className="vt-h2">{scene?.title ?? ""}</p></div></div>;
  }

  return (
    <div className="vp la-vp" ref={root} tabIndex={0} role="region" aria-roledescription="video player"
         aria-label={`Video: ${title}. Space plays or pauses, the arrow keys change scene, C turns captions on or off.`} onKeyDown={onKey}>
      <div className="vp-screen">
        <div className="vp-stage" onClick={() => clock.toggle()}>
          {stage}
          <div className="vp-wait" hidden={!snap?.waiting} role="status">
            <span className="vp-spin" aria-hidden="true" />
            <p>{pendingNo ? `Scene ${pendingNo} is being made…` : "The next scene is being made…"}</p>
          </div>
          <button type="button" className="vp-big" hidden={!!snap?.started && !snap?.ended} aria-label={snap?.ended ? "Play again" : "Play"}
                  onClick={(e) => { e.stopPropagation(); clock.play(); }}><span className="vp-tri" aria-hidden="true" /></button>
        </div>
        <div className="vp-cap" hidden={!cc}>{snap?.caption ?? ""}</div>
      </div>
      <div className="vp-bar">
        <div className="vp-row">
          <button type="button" className={`vp-play${snap?.playing ? " on" : ""}`} aria-label={snap?.playing ? "Pause" : "Play"} aria-pressed={!!snap?.playing}
                  onClick={() => clock.toggle()}><span className="vp-tri" aria-hidden="true" /></button>
          <div className="vp-tl" aria-hidden="true">
            <div className="vp-track"><i className="vp-fill" style={{ width: `${Math.round(progress * 100)}%` }} />
              <div className="vp-marks">{scenes.filter((s) => s.status !== "failed").map((s, i) => (
                <span key={s.index} className={`vp-seg${i ? " mk" : ""}${s.status === "pending" ? " pending" : ""}`}
                      style={{ left: `${(i / Math.max(1, n)) * 100}%`, width: `${100 / Math.max(1, n)}%` }} />))}</div>
            </div>
          </div>
          <span className="vp-time">{cue?.kind === "intro" || !cue ? "Intro" : cue.kind === "outro" ? "Recap" : `Scene ${pos + 1} of ${n}`}</span>
        </div>
        <div className="vp-row vp-row2">
          <button type="button" className="vp-speed" onClick={() => clock.prev()} aria-label="Previous scene">‹ Prev</button>
          <button type="button" className="vp-speed" onClick={() => clock.next()} aria-label="Next scene">Next ›</button>
          <span className="vp-chap">{cue?.kind === "outro" ? "Recap" : scene?.title ?? "Introduction"}</span>
          <label className="vp-speedlab small">
            <span className="sr-only">Speed</span>
            <select className="vp-speed" value={snap?.rate ?? 1} onChange={(e) => setRate(Number(e.target.value))} aria-label="Speed">
              {RATES.map((r) => <option key={r} value={r}>{r}×</option>)}
            </select>
          </label>
          <button type="button" className="vp-cc" aria-pressed={cc} onClick={toggleCc} aria-label="Captions">CC</button>
          <button type="button" className="vp-cc" onClick={openReadAloudSettings} aria-label="Read Aloud settings" title="Read Aloud settings"><GearIcon /></button>
        </div>
      </div>
      <ol className="vp-chapters" aria-label="Scenes">
        {scenes.filter((s) => s.status !== "failed").map((s, i) => (
          <li key={s.index}>
            <button type="button" className={`vp-chb${s.status === "pending" ? " pending" : ""}`} aria-current={scene?.index === s.index ? "true" : undefined}
                    onClick={() => clock.goScene(s.index)}>
              <span className="vp-cht">{i + 1}. {s.title}</span>
              <small>{s.status === "pending" ? "being made" : s.source === "fallback" ? "from the page" : s.kept ? "kept" : `${s.beats.length} parts`}</small>
            </button>
          </li>
        ))}
      </ol>
      <details className="vp-tr">
        <summary>Transcript</summary>
        <ol>
          {hook ? <li><b>Intro.</b> {hook}</li> : null}
          {ready.map((s) => <li key={s.index}><b>{s.title}.</b> {s.beats.join(" ")}</li>)}
          {complete && takeaways.length ? <li><b>Recap.</b> {takeaways.join(" ")}</li> : null}
        </ol>
      </details>
    </div>
  );
}
