// "How do you want to learn?": simple choices in plain words, with a live preview of what they mean.
import { useEffect, useId, useState } from "react";
import { prefsApi, type LearningChoices, type PreferenceChoices, type PreferencePreview, type PrefsApi } from "./prefsApi";
import "./create.css";

interface Props {
  value: LearningChoices;
  onChange: (next: LearningChoices) => void;
  api?: PrefsApi;
  /** milliseconds to wait after a change before the preview is asked for */
  delay?: number;
}

export function LearningPrefs({ value, onChange, api = prefsApi, delay = 250 }: Props) {
  const id = useId();
  const [choices, setChoices] = useState<PreferenceChoices | null>(null);
  const [failed, setFailed] = useState(false);
  const [preview, setPreview] = useState<PreferencePreview | null>(null);

  useEffect(() => {
    let alive = true;
    api.get().then((c) => alive && setChoices(c)).catch(() => alive && setFailed(true));
    return () => { alive = false; };
  }, [api]);

  const key = JSON.stringify(value);
  useEffect(() => {
    if (!choices) return;
    const ctl = new AbortController();
    const t = setTimeout(() => {
      api.preview(value, ctl.signal).then((p) => !ctl.signal.aborted && setPreview(p)).catch(() => !ctl.signal.aborted && setPreview(null));
    }, delay);
    return () => { clearTimeout(t); ctl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, choices, api, delay]);

  if (failed) return <p className="small mute">Couldn't load these choices; the usual settings will be used.</p>;
  if (!choices) return <p className="small mute">Loading…</p>;
  const current = (k: string) => String(value[k] ?? choices.defaults[k] ?? "");
  const m = choices.sessionMinutes;
  const minutes = Number(value[m.key] ?? m.default);

  return (
    <div className="la-learn">
      <h2 className="la-learn-h">How do you want to learn?</h2>
      <div className="la-learn-grid">
        {choices.fields.map((f) => {
          const on = f.options.find((o) => o.value === current(f.key));
          return (
            <fieldset key={f.key} className="la-choice">
              <legend>{f.label}</legend>
              <div className="la-seg" role="radiogroup" aria-label={f.label}>
                {f.options.map((o) => (
                  <label key={o.value} className={current(f.key) === o.value ? "on" : ""} title={o.help}>
                    <input type="radio" name={`${id}-${f.key}`} value={o.value} checked={current(f.key) === o.value}
                      onChange={() => onChange({ ...value, [f.key]: o.value })} />
                    <span>{o.label}</span>
                  </label>
                ))}
              </div>
              {on?.help && <small className="la-seg-help">{on.help}</small>}
            </fieldset>
          );
        })}
        <div className="la-choice">
          <label htmlFor={`${id}-min`} className="la-choice-label">{m.label} <b>{minutes} min</b></label>
          <input id={`${id}-min`} type="range" min={m.min} max={m.max} step={m.step} value={minutes}
            onChange={(e) => onChange({ ...value, [m.key]: Number(e.target.value) })} />
        </div>
      </div>
      <div className="la-preview" role="status" aria-live="polite">
        {preview ? <><b>{preview.summary}</b> <span className="mute">{preview.detail}</span></> : <span className="mute">Working out what this means…</span>}
      </div>
    </div>
  );
}
