// Very small Read Aloud controls shown beside the content being read: play or pause, stop, slower, speed, faster,
// back and forward one sentence, a thin progress line and a gear that opens the Read Aloud settings. Everything
// goes through lib/speech.ts, so it works for every local voice. With no `owner` the bar controls whatever is being
// read; with one, it shows as active only while that owner is read, and Play starts `target`.
import { useId } from "react";
import { pauseSpeaking, resumeSpeaking, setRate, skip, speakElements, stopSpeaking, useSpeech } from "../lib/speech";
import { useVoicePrefs } from "../lib/voice";
import { BackIcon, ForwardIcon, GearIcon, MinusIcon, PauseIcon, PlayIcon, PlusIcon, StopIcon } from "./icons";
import { openReadAloudSettings } from "./prefs";
import { rateLabel, stepRate } from "./rates";
import "./readaloud.css";

export interface ReadAloudBarProps {
  // The elements Play reads when nothing is being read (the readable blocks inside each)
  target?: () => HTMLElement[];
  // Names this bar's reading, so other bars and Listen buttons do not show as active
  owner?: string;
  // Heading used in the screen-reader name of the group
  title?: string;
  className?: string;
}

export interface ControlsProps {
  active: boolean; paused: boolean; index: number; total: number; rate: number; needsVoice: boolean; canPlay: boolean;
  label: string; className?: string;
  onPlayPause: () => void; onStop: () => void; onSkip: (n: number) => void; onRate: (dir: -1 | 1) => void; onSettings: () => void;
}

// The controls themselves, without lib state, so the preview page can show every state
export function ReadAloudControls(p: ControlsProps) {
  const { active, paused, index, total } = p;
  const done = total ? Math.min(100, Math.round(((index + (paused ? 0 : 0.5)) / total) * 100)) : 0;
  const playLabel = !active ? "Play" : paused ? "Resume" : "Pause";
  return (
    <div className={`ra-bar noread ${active ? "ra-on" : ""} ${p.className ?? ""}`.trim()} role="group" aria-label={p.label}>
      <div className="ra-row">
        <button type="button" className="ra-b" onClick={p.onPlayPause} disabled={!p.canPlay} aria-label={playLabel} title={playLabel}>
          {active && !paused ? <PauseIcon /> : <PlayIcon />}
        </button>
        <button type="button" className="ra-b" onClick={p.onStop} disabled={!active} aria-label="Stop" title="Stop"><StopIcon /></button>
        <button type="button" className="ra-b" onClick={() => p.onSkip(-1)} disabled={!active || index <= 0} aria-label="Previous sentence" title="Previous sentence"><BackIcon /></button>
        <button type="button" className="ra-b" onClick={() => p.onSkip(1)} disabled={!active} aria-label="Next sentence" title="Next sentence"><ForwardIcon /></button>
        <span className="ra-speed">
          <button type="button" className="ra-b" onClick={() => p.onRate(-1)} aria-label="Slower" title="Slower"><MinusIcon /></button>
          <output className="ra-rate" aria-label="Reading speed">{rateLabel(p.rate)}</output>
          <button type="button" className="ra-b" onClick={() => p.onRate(1)} aria-label="Faster" title="Faster"><PlusIcon /></button>
        </span>
        <button type="button" className="ra-b ra-gear" onClick={p.onSettings} aria-label="Read Aloud settings" title="Read Aloud settings" aria-haspopup="dialog"><GearIcon /></button>
      </div>
      <div className="ra-line" role="progressbar" aria-label="Reading progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={done}
        aria-valuetext={active && total ? `Sentence ${index + 1} of ${total}` : "Not reading"}><i style={{ width: `${done}%` }} /></div>
      {p.needsVoice && !active && (
        <button type="button" className="ra-need small" onClick={p.onSettings}>No voice installed: open Read Aloud settings</button>
      )}
    </div>
  );
}

export function ReadAloudBar({ target, owner, title, className }: ReadAloudBarProps) {
  const sp = useSpeech();
  const prefs = useVoicePrefs();
  const uid = useId();
  const active = sp.speaking && (owner === undefined || sp.owner === owner);
  const playPause = () => {
    if (!active) {
      const els = target ? target() : [];
      if (els.length) speakElements(els, owner ?? `bar:${uid}`, title ?? "");
    } else if (sp.paused) resumeSpeaking();
    else pauseSpeaking();
  };
  return (
    <ReadAloudControls active={active} paused={active && sp.paused} index={sp.index} total={active ? sp.total : 0} rate={prefs.rate}
      needsVoice={sp.needsVoice} canPlay={active || (!!target && !sp.needsVoice)} className={className}
      label={title ? `Read aloud: ${title}` : "Read aloud controls"}
      onPlayPause={playPause} onStop={stopSpeaking} onSkip={skip} onRate={(d) => setRate(stepRate(prefs.rate, d))} onSettings={openReadAloudSettings} />
  );
}
