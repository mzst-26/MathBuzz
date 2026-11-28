// Read Aloud settings (the Read Aloud section, opened from the gear of the controls), with the same parts as the Study Hub panel: the engine (best installed,
// Phonon, Pocket TTS, Kokoro, Kitten TTS, Piper), the voice with its accent and gender, the speed, "scroll to
// follow", Test voice and Close. Only local voices: when one is missing, the "Install a voice" card installs it in
// the background (POST /api/voices/install) and shows the progress. Choices are saved by lib/voice.ts.
import { useCallback, useEffect, useRef, useState } from "react";
import {
  lastVoiceStats, recheckVoice, say, setVoicePrefs, stop, useVoiceInfo, useVoicePrefs, voiceEngines,
  type EngineOption, type EnginePref, type PrefsUpdate,
} from "../lib/voice";
import { installStatus, type InstallStatus } from "../lib/voiceInstall";
import { InstallButton } from "../install";
import { readHighlight, writeHighlight } from "../readaloud/prefs";
import { RATES, rateLabel } from "../readaloud/rates";
import "./voiceSettings.css";

const SAMPLE = "Hello. This is how I will read your units aloud. Equations like gamma squared are spoken in words.";
const NAMES: Record<string, string> = { phonon: "Phonon", pocket: "Pocket TTS", kokoro: "Kokoro", kitten: "Kitten TTS", piper: "Piper", none: "No voice" };
const POLL_MS = 1000;

// Seconds with one decimal
function sec(ms: number): string {
  return `${(ms / 1000).toFixed(1)} s`;
}

// What Test voice reports after speaking
function testReport(): string {
  const s = lastVoiceStats();
  if (!s || s.engine === "none") return "Nothing was spoken: no voice is installed yet.";
  const first = s.firstAudioMs != null ? ` First sentence after ${sec(s.firstAudioMs)}` : "";
  const load = s.loadedNow && s.loadMs != null ? ` (loading the model took ${sec(s.loadMs)}; later sentences start sooner).` : ".";
  return `Spoken with ${NAMES[s.engine]}${s.backend ? ` (${s.backend})` : ""}.${first}${load}`;
}

// The engine whose voices the picker shows: the one speaking now (auto), else the chosen one
function shownEngine(engines: EngineOption[], pref: EnginePref, speaking: string): EngineOption | undefined {
  const id = pref === "auto" ? speaking : pref;
  return engines.find((e) => e.id === id);
}

export interface InstallCardProps {
  // Ask for the card as the main message (no voice installed) rather than an extra
  prominent?: boolean;
}

// "Install a voice": one button per engine with its size, licence and quality, then the installer's progress.
// Refuses a second install while one runs (the server refuses too). Each button is the
// shared InstallButton (one-click installs, U2). Exported so other views can show it in place of
// a Listen button when no voice is installed.
export function InstallVoiceCard({ prominent = false }: InstallCardProps) {
  const [status, setStatus] = useState<InstallStatus | null>(null);
  const [error, setError] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const alive = useRef(true);

  const refresh = useCallback(async () => {
    try {
      const s = await installStatus();
      if (!alive.current) return;
      setStatus(s);
      if (s.running) {
        timer.current = setTimeout(refresh, POLL_MS);
        return;
      }
      // a finished install: the engines list picks up the new voice
      if (s.state === "done") recheckVoice();
    } catch (e) {
      if (alive.current) setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    alive.current = true;
    refresh();
    return () => {
      alive.current = false;
      if (timer.current) clearTimeout(timer.current);
    };
  }, [refresh]);

  const choices = (status?.choices ?? []).filter((c) => !c.installed);
  const running = !!status?.running;
  if (!status && !error) return null;
  if (!choices.length && !running && !error && status?.state !== "failed") return null;
  return (
    <div className={`la-install${prominent ? " la-install-main" : ""}`} role="group" aria-labelledby="la-install-h">
      <h4 id="la-install-h">Install a voice</h4>
      <p className="small mute">
        {prominent ? "No voice is installed yet, so nothing can be read aloud. " : ""}
        Voices run on this computer. Each download is pinned and checked against its checksum.
      </p>
      <ul className="la-install-list">
        {choices.map((c) => (
          <li key={c.id}>
            <div className="la-install-head">
              <b>{c.label}</b>
              <InstallButton id={`voice:${c.id}`} hideSize onChange={(e) => { if (e?.installed) { recheckVoice(); void refresh(); } }} />
            </div>
            <p className="small">{c.quality}</p>
            <p className="small mute">{c.size} · {c.licence}</p>
          </li>
        ))}
      </ul>
      {status && status.state !== "idle" && <InstallProgress status={status} />}
      {error && <p className="small la-install-err" role="alert">{error}</p>}
    </div>
  );
}

// The installer's state, a progress bar while a download runs, and the last lines of its output
function InstallProgress({ status }: { status: InstallStatus }) {
  const name = NAMES[status.engine ?? ""] ?? status.engine ?? "";
  const label = status.running ? `Installing ${name}…` : status.state === "done" ? `${name} installed.` : `${name} was not installed.`;
  return (
    <div className="la-install-prog" role="status" aria-live="polite">
      <p className="small"><b>{label}</b></p>
      {status.running && (
        <progress max={100} value={status.percent ?? undefined} aria-label={`Installing ${name}`}>
          {status.percent != null ? `${Math.round(status.percent)}%` : ""}
        </progress>
      )}
      {status.log.length > 0 && <pre className="la-install-log">{status.log.slice(-6).join("\n")}</pre>}
    </div>
  );
}

export interface VoiceSettingsProps {
  // Shows a Close button that calls this (the Study Hub panel had one)
  onClose?: () => void;
}

export function VoiceSettings({ onClose }: VoiceSettingsProps = {}) {
  const info = useVoiceInfo();
  const prefs = useVoicePrefs();
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState("");
  const [hl, setHl] = useState(readHighlight);
  const engines = voiceEngines();
  const testingRef = useRef(false);
  testingRef.current = testing;
  // closing the settings ends a test, not a read-aloud
  useEffect(() => () => { if (testingRef.current) stop(); }, []);

  const update = (p: PrefsUpdate) => {
    stop();
    setVoicePrefs(p);
    setResult("");
  };
  const test = async () => {
    if (testing) {
      stop();
      setTesting(false);
      return;
    }
    setTesting(true);
    setResult("");
    try {
      await say(SAMPLE);
      setResult(testReport());
    } finally {
      setTesting(false);
    }
  };

  const shown = shownEngine(engines, prefs.engine, info.engine);
  const voices = shown && shown.installed ? shown.voices : [];
  const saved = shown ? prefs.voices[shown.id] : undefined;
  const fallbackVoice = voices.some((v) => v.id === info.voice) ? info.voice : voices[0]?.id ?? "";
  const chosenVoice = saved && voices.some((v) => v.id === saved) ? saved : fallbackVoice;
  const anyInstalled = engines.some((e) => e.installed);
  const options: [EnginePref, string, boolean][] = [["auto", "Best installed", anyInstalled]];
  for (const e of engines) options.push([e.id, e.id === "phonon" ? "Phonon, most natural" : e.label, e.installed]);

  return (
    <section className="la-voice" aria-labelledby="dp-voice-h">
      <h3 id="dp-voice-h">Read Aloud settings</h3>
      <p className="small mute">Press Listen on any section or step. Equations are spoken in words.</p>
      <p className="small mute la-voice-stat" role="status">
        <b>{NAMES[info.engine] ?? "Voice"}</b>
        {info.detail ? ` · ${info.detail}` : ""}
      </p>
      <fieldset className="la-voice-engines">
        <legend className="small">Voice engine</legend>
        {options.map(([k, label, ok]) => (
          <label key={k} className={`small${ok ? "" : " mute"}`} title={ok ? undefined : "Not installed"}>
            <input type="radio" name="la-voice-engine" value={k} checked={prefs.engine === k}
              disabled={!ok && prefs.engine !== k} onChange={() => update({ engine: k })} />
            {label}
          </label>
        ))}
      </fieldset>
      <div className="la-voice-row">
        <label className="small" htmlFor="dp-voice">Voice</label>
        <select id="dp-voice" value={chosenVoice} disabled={!voices.length}
          onChange={(e) => { if (shown) update({ voices: { [shown.id]: e.target.value } }); }}>
          {voices.length ? voices.map((v) => <option key={v.id} value={v.id}>{v.label}</option>) : <option value="">—</option>}
        </select>
        <label className="small" htmlFor="dp-rate">Speed</label>
        <select id="dp-rate" value={String(prefs.rate)} onChange={(e) => update({ rate: Number(e.target.value) })}>
          {(RATES.includes(prefs.rate) ? RATES : [...RATES, prefs.rate].sort((a, b) => a - b)).map((r) => <option key={r} value={String(r)}>{rateLabel(r)}</option>)}
        </select>
        <label className="small la-voice-follow">
          <input type="checkbox" checked={prefs.follow} onChange={(e) => setVoicePrefs({ follow: e.target.checked })} />
          scroll to follow
        </label>
        <label className="small la-voice-follow">
          <input type="checkbox" checked={hl} onChange={(e) => { writeHighlight(e.target.checked); setHl(e.target.checked); }} />
          highlight the text being read
        </label>
      </div>
      <div className="la-voice-row">
        <button type="button" onClick={test} aria-pressed={testing} disabled={info.needsInstall}>{testing ? "Stop" : "Test voice"}</button>
        <button type="button" className="la-link" onClick={() => { recheckVoice(); }}>Check again</button>
        {onClose && <button type="button" onClick={onClose}>Close</button>}
      </div>
      {result && <p className="small mute la-voice-res" role="status">{result}</p>}
      <InstallVoiceCard prominent={info.needsInstall} />
    </section>
  );
}
