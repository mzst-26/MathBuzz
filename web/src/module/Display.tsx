// The Study Hub "Display" menu: ten presets (hub.css data-preset) plus light / dark / system.
// Stored like the Study Hub (localStorage hub:display = {id, t}); the theme in la-theme. Read-aloud settings are in the Read Aloud section (readaloud/).
import { useEffect, useRef, useState, type KeyboardEvent } from "react";

export const PRESETS = [
  { id: "parchment", name: "Parchment", d: "The default: warm paper and a reading serif. Light or dark follows your choice below." },
  { id: "large", name: "Parchment, large text", d: "The same look with text about a fifth larger and slightly heavier." },
  { id: "night", name: "Night parchment", d: "Charcoal paper with warm light text, always dark." },
  { id: "hc-light", name: "High contrast light", d: "Near-black on off-white, bolder text, strong borders, underlined links." },
  { id: "hc-dark", name: "High contrast dark", d: "Bright text on near-black, bolder text, strong borders." },
  { id: "sepia", name: "Sepia, low glare", d: "Darker warm paper and brown ink for long sessions." },
  { id: "easy", name: "Easy reading", d: "A rounded sans throughout, wider letter and line spacing, no italics." },
  { id: "sans", name: "Clean sans", d: "Inter for everything on neutral grey paper." },
  { id: "compact", name: "Compact", d: "Smaller text and tighter spacing to see more at once." },
  { id: "lowvis", name: "Low vision", d: "Very large bold text, thick focus rings and borders, bigger buttons." },
] as const;

export type Theme = "system" | "light" | "dark";
const IDS: string[] = PRESETS.map((p) => p.id);

export function readPreset(): string {
  try { const v = JSON.parse(localStorage.getItem("hub:display") ?? "null"); if (v && IDS.includes(v.id)) return v.id; } catch { /* none */ }
  return "parchment";
}
export function readTheme(): Theme {
  try { const t = localStorage.getItem("la-theme"); if (t === "light" || t === "dark") return t; } catch { /* none */ }
  return "system";
}
export function applyDisplay(preset: string, theme: Theme): void {
  const r = document.documentElement;
  r.dataset.preset = preset;
  if (theme === "system") r.removeAttribute("data-theme"); else r.setAttribute("data-theme", theme);
}

export function DisplayMenu() {
  const [open, setOpen] = useState(false);
  const [preset, setPreset] = useState(readPreset);
  const [theme, setTheme] = useState<Theme>(readTheme);
  const btn = useRef<HTMLButtonElement>(null);
  const pop = useRef<HTMLDivElement>(null);

  useEffect(() => {
    applyDisplay(preset, theme);
    try {
      localStorage.setItem("hub:display", JSON.stringify({ id: preset, t: Date.now() }));
      if (theme === "system") localStorage.removeItem("la-theme"); else localStorage.setItem("la-theme", theme);
    } catch { /* storage unavailable */ }
    window.dispatchEvent(new CustomEvent("hub:preset", { detail: { id: preset } }));
    window.dispatchEvent(new Event("resize"));
  }, [preset, theme]);

  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => { if (!(e.target as Element).closest("#hub-display-pop,#hub-display")) setOpen(false); };
    document.addEventListener("pointerdown", out, true);
    pop.current?.querySelector<HTMLElement>('[aria-checked="true"]')?.focus();
    return () => document.removeEventListener("pointerdown", out, true);
  }, [open]);

  const close = () => { setOpen(false); btn.current?.focus(); };
  const keys = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    const k = e.key; let j = -1;
    if (k === "ArrowRight" || k === "ArrowDown") j = (i + 1) % PRESETS.length;
    else if (k === "ArrowLeft" || k === "ArrowUp") j = (i - 1 + PRESETS.length) % PRESETS.length;
    else if (k === "Home") j = 0; else if (k === "End") j = PRESETS.length - 1;
    if (j >= 0) { e.preventDefault(); setPreset(PRESETS[j].id); (pop.current?.querySelectorAll<HTMLElement>(".dp-card")[j])?.focus(); }
  };

  return (
    <>
      <button ref={btn} type="button" id="hub-display" aria-label="Display: colours, text size and fonts" aria-expanded={open}
        aria-controls="hub-display-pop" aria-haspopup="dialog" onClick={() => setOpen((o) => !o)}>
        <span className="lg-only">Display</span><span className="sm-only" aria-hidden="true">Aa</span>
      </button>
      {open && (
        <div id="hub-display-pop" ref={pop} className="noread" role="dialog" aria-labelledby="dp-h"
          onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } }}>
          <h2 id="dp-h">Display</h2>
          <p className="small dp-intro">Colours, contrast and text size for every page. Saved for next time.</p>
          <div className="la-theme" role="radiogroup" aria-label="Light or dark">
            <span className="small">Light or dark</span>
            {(["system", "light", "dark"] as Theme[]).map((t) => (
              <button key={t} type="button" role="radio" aria-checked={theme === t} onClick={() => setTheme(t)}>
                {t === "system" ? "Follow my system" : t === "light" ? "Light" : "Dark"}
              </button>
            ))}
          </div>
          <div className="dp-grid" role="radiogroup" aria-labelledby="dp-h">
            {PRESETS.map((p, i) => (
              <button key={p.id} type="button" className="dp-card" title={p.d} role="radio" data-id={p.id} aria-checked={p.id === preset}
                tabIndex={p.id === preset ? 0 : -1} onClick={() => setPreset(p.id)} onKeyDown={(e) => keys(e, i)}>
                <span className="dp-aa" data-preset={p.id} aria-hidden="true">A<i>a</i></span><b>{p.name}</b><small>{p.d}</small>
              </button>
            ))}
          </div>
          <div className="dp-foot">
            <p className="small mute">Arrow keys move between options.</p>
            <button type="button" onClick={close}>Close</button>
          </div>
        </div>
      )}
    </>
  );
}
