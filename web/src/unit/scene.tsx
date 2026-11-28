/* A scene visual on a unit page (Visual.kind "scene"): a designed, animated picture from the kit (web/src/kit, the
   Study Hub's recipes). The server checked the model's slots; here the kit builds the picture (fillRecipe) and
   SceneView draws it. The student steps through it beat by beat (Previous / Next / Play, arrow keys), and each
   beat's spoken line is shown as a caption. Loaded lazily (its own chunk), so pages without scenes stay light. */
import { useEffect, useMemo, useRef, useState } from "react";
import { fillRecipe, SceneView } from "../kit";
import type { Visual } from "../lib/module";
import "./scene.css";

const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));

export default function SceneVisual({ v }: { v: Visual }) {
  const filled = useMemo(() => {
    try { return fillRecipe(String(v.recipe ?? ""), v.slots ?? {}); } catch { return { spec: null, issues: ["could not fill"], says: [] }; }
  }, [v.recipe, v.slots]);
  const beats = useMemo(() => (Array.isArray(filled.spec?.beats) ? filled.spec!.beats!.slice(0, 8) : []), [filled]);
  const n = beats.length;
  const [k, setK] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [big, setBig] = useState(false);       // enlarged: the scene fills the window (labels readable on small columns)
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (big) closeRef.current?.focus(); }, [big]);
  const timer = useRef<number | undefined>(undefined);
  const go = (i: number) => setK(clamp(i, 0, Math.max(0, n - 1)));

  // Play: one beat after another, each held for about as long as its line takes to read
  useEffect(() => {
    if (!playing) return;
    if (k >= n - 1) { setPlaying(false); return; }
    const words = String(beats[k]?.say ?? "").split(/\s+/).filter(Boolean).length;
    timer.current = window.setTimeout(() => setK((x) => x + 1), clamp(words * 380, 2600, 9000));
    return () => window.clearTimeout(timer.current);
  }, [playing, k, n, beats]);

  if (!filled.spec || !n) return <p className="small mute">This picture could not be drawn.</p>;
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowRight") { e.preventDefault(); setPlaying(false); go(k + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); setPlaying(false); go(k - 1); }
    else if (e.key === "Home") { e.preventDefault(); setPlaying(false); go(0); }
    else if (e.key === "End") { e.preventDefault(); setPlaying(false); go(n - 1); }
    else if (e.key === "Escape" && big) { e.preventDefault(); setBig(false); }
  };
  const play = () => { if (playing) { setPlaying(false); return; } if (k >= n - 1) setK(0); setPlaying(true); };
  const say = String(beats[k]?.say ?? "");
  return (
    <div className={"vscene" + (big ? " big" : "")} role={big ? "dialog" : "group"} aria-modal={big || undefined} aria-roledescription="animated picture"
      aria-label={`${v.title || "Picture"}. ${n} parts. Use the left and right arrow keys to step through.`} onKeyDown={onKey}>
      <SceneView spec={filled.spec} beat={k} animate={!reduced()} label={v.title || "Picture"} />
      <p className="vscene-cap" aria-live="polite"><span className="vscene-n">{k + 1}/{n}</span> {say}</p>
      <div className="vstage-nav">
        <button type="button" onClick={() => { setPlaying(false); go(k - 1); }} disabled={k === 0} aria-label="Previous beat">◀ Previous</button>
        <button type="button" className="vscene-play" onClick={play} aria-pressed={playing} aria-label={playing ? "Pause" : "Play the picture"}>{playing ? "❚❚ Pause" : "▶ Play"}</button>
        <span className="vdots">
          {beats.map((_, i) => (
            <button key={i} type="button" className={i === k ? "on" : undefined} aria-current={i === k ? "step" : undefined}
              aria-label={`Part ${i + 1} of ${n}`} onClick={() => { setPlaying(false); go(i); }} />
          ))}
        </span>
        <button type="button" onClick={() => { setPlaying(false); go(k + 1); }} disabled={k >= n - 1} aria-label="Next beat">Next ▶</button>
        <button type="button" ref={big ? closeRef : undefined} className="vscene-big" onClick={() => setBig(!big)} aria-pressed={big}
          aria-label={big ? "Close the enlarged picture" : "Enlarge the picture"}>{big ? "✕ Close" : "⤢ Enlarge"}</button>
      </div>
    </div>
  );
}
