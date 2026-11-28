// The dedicated Read Aloud settings section: a panel like Display, opened by the gear in the controls (or
// openReadAloudSettings()). Mount it once per page, next to DisplayMenu. Holds every read-aloud setting.
import { useEffect, useRef, useState } from "react";
import { VoiceSettings } from "../module/VoiceSettings";
import { OPEN_EVENT } from "./prefs";
import "./readaloud.css";

export function ReadAloudSettingsHost() {
  const [open, setOpen] = useState(false);
  const pop = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const on = () => { opener.current = document.activeElement as HTMLElement | null; setOpen(true); };
    window.addEventListener(OPEN_EVENT, on);
    return () => window.removeEventListener(OPEN_EVENT, on);
  }, []);
  useEffect(() => {
    if (!open) return;
    pop.current?.querySelector<HTMLElement>("input,select,button")?.focus();
    const out = (e: PointerEvent) => {
      const t = e.target as Element;
      if (!t.closest("#la-ra-pop,.ra-gear")) setOpen(false);
    };
    document.addEventListener("pointerdown", out, true);
    return () => document.removeEventListener("pointerdown", out, true);
  }, [open]);

  const close = () => { setOpen(false); opener.current?.focus(); };
  if (!open) return null;
  return (
    <div id="la-ra-pop" ref={pop} className="noread" role="dialog" aria-labelledby="dp-voice-h"
      onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } }}>
      <VoiceSettings onClose={close} />
    </div>
  );
}
