// The Import page: choose a course file, see what it holds and whether it checks out, then choose copy or replace.
import { useId, useRef, useState } from "react";
import type { ImportDone, InspectResult, Preview, SharingApi } from "./api";
import { countsLine, modeOf, reasonText, sizeText, type ImportChoice } from "./text";
import "./sharing.css";

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function ImportPage({ api, onOpen }: { api: SharingApi; onOpen?: (spaceId: string) => void }) {
  const [checking, setChecking] = useState(false);
  const [result, setResult] = useState<InspectResult | null>(null);
  const [fileName, setFileName] = useState("");
  const [choice, setChoice] = useState<ImportChoice>({ kind: "none" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState<ImportDone | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const id = useId();

  const choose = async (file: File | undefined) => {
    if (!file) return;
    setChecking(true); setErr(""); setResult(null); setDone(null); setChoice({ kind: "none" }); setFileName(file.name);
    try { setResult(await api.inspect(file)); }
    catch (e) { setErr(errText(e)); }
    finally { setChecking(false); }
  };

  const mode = modeOf(choice);
  const run = async () => {
    if (!result || !result.ok || mode === null) return;
    setBusy(true); setErr("");
    try { setDone(await api.importCourse(result.uploadId, mode, choice.kind === "replace" && choice.confirmed)); }
    catch (e) { setErr(errText(e)); }
    finally { setBusy(false); }
  };

  const reset = () => {
    setResult(null); setDone(null); setErr(""); setFileName(""); setChoice({ kind: "none" });
    if (input.current) input.current.value = "";
  };

  return (
    <section className="sh-page">
      <h2>Import a course</h2>
      <p className="sh-note">
        A .lacourse file someone sent you. It is checked first; nothing is added until you choose.
      </p>
      <label className="sh-file">
        <span className="sh-drop-ic" aria-hidden="true">⬆</span>
        <span><b>Choose a course file</b><small>.lacourse</small></span>
        <input ref={input} type="file" accept=".lacourse,application/zip" disabled={checking || busy}
          onChange={(e) => void choose(e.target.files?.[0])} />
      </label>
      {checking && <p role="status">Checking {fileName}…</p>}
      {err && <p className="sh-err" role="alert">{err}</p>}
      {result && !result.ok && <Problems lines={result.errors} />}
      {result && result.ok && !done && (
        <PreviewView preview={result.preview} id={id} choice={choice} setChoice={setChoice} />
      )}
      {result && result.ok && !done && (
        <div className="sh-actions">
          <button type="button" onClick={reset}>Cancel</button>
          <button type="button" className="primary" disabled={busy || mode === null} onClick={() => void run()}>
            {busy ? "Importing…" : choice.kind === "replace" ? "Replace the course" : "Import"}
          </button>
        </div>
      )}
      {done && (
        <section className="sh-block" role="status">
          <h3>Imported “{done.title}”</h3>
          <p>
            {done.mode === "copy" ? "Added as a new course." : `Replaced the course, ${done.replacedUnits} earlier units were removed.`}{" "}
            {done.units} units are ready to study.
          </p>
          {done.warnings.length > 0 && <ul>{done.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>}
          <div className="sh-actions">
            <button type="button" onClick={reset}>Import another</button>
            {onOpen && <button type="button" className="primary" onClick={() => onOpen(done.spaceId)}>Open the course</button>}
          </div>
        </section>
      )}
    </section>
  );
}

/** The plain list of reasons a file could not be imported. */
export function Problems({ lines }: { lines: string[] }) {
  return (
    <section className="sh-block sh-bad" role="alert" aria-label="This file cannot be imported">
      <h3>This file cannot be imported</h3>
      <p>{lines[0]}</p>
      {lines.length > 1 && <ul>{lines.slice(1).map((l, i) => <li key={i}>{l}</li>)}</ul>}
      <p className="sh-note">Nothing was changed. Ask the sender to export the course again, or try another file.</p>
    </section>
  );
}

function PreviewView({ preview, id, choice, setChoice }: {
  preview: Preview; id: string; choice: ImportChoice; setChoice: (c: ImportChoice) => void;
}) {
  const v = preview.verification;
  const first = preview.conflicts[0];
  const target = choice.kind === "replace" ? choice.spaceId : "";
  return (
    <>
      <section className="sh-block" aria-labelledby={`${id}-p`}>
        <h3 id={`${id}-p`}>{preview.title}</h3>
        {preview.description && <p>{preview.description}</p>}
        <p className="sh-note">{countsLine(preview.counts)} · {sizeText(preview.size)}</p>
        <ul className="sh-units">
          {preview.units.map((u, i) => <li key={i}>{u.title} <span className="sh-note">({u.sections} sections)</span></li>)}
        </ul>
        {preview.warnings.length > 0 && (
          <div className="sh-warn"><b>The sender left some things out</b>
            <ul>{preview.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul></div>
        )}
      </section>
      <section className="sh-block" aria-label="Checks">
        <h4>Checks</h4>
        <ul className="sh-checks">
          <li className={v.hashesOk ? "sh-pass" : "sh-fail"}>Every file matches its fingerprint ({v.files} files)</li>
          <li className={v.schemaOk ? "sh-pass" : "sh-fail"}>The course structure is valid</li>
          <li className={v.linksOk ? "sh-pass" : "sh-fail"}>All parts point at each other correctly</li>
          <li className="sh-pass">Format version {preview.packageVersion}.{preview.schemaVersion}{preview.upgradedFrom ? `, upgraded from version ${preview.upgradedFrom}` : ""}</li>
        </ul>
        <p className="sh-note">Package fingerprint {preview.fingerprint.slice(0, 16)}… (ask the sender to read theirs out if you want to be sure).</p>
      </section>
      <fieldset className="sh-block sh-choice">
        <legend>How do you want to import it?</legend>
        {first && (
          <p className="sh-warn">
            You already have “{first.title}”: {reasonText(first.reasons)}. Choose what to do, nothing is replaced unless
            you pick replace and confirm it.
          </p>
        )}
        <label className="sh-opt">
          <input type="radio" name={`${id}-m`} checked={choice.kind === "copy"} onChange={() => setChoice({ kind: "copy" })} />
          <span><b>Add as a new course</b><br /><small>Keeps everything you have. Recommended.</small></span>
        </label>
        <label className="sh-opt">
          <input type="radio" name={`${id}-m`} checked={choice.kind === "replace"} disabled={preview.conflicts.length === 0}
            onChange={() => setChoice({ kind: "replace", spaceId: first ? first.spaceId : "", confirmed: false })} />
          <span><b>Replace a course I already have</b><br />
            <small>{preview.conflicts.length === 0 ? "Only possible when a course with the same id or title exists." :
              "The course content is swapped. Your progress on the replaced course is removed with it."}</small></span>
        </label>
        {choice.kind === "replace" && (
          <div className="sh-replace">
            <label>Course to replace{" "}
              <select value={target} onChange={(e) => setChoice({ kind: "replace", spaceId: e.target.value, confirmed: false })}>
                {preview.conflicts.map((c) => <option key={c.spaceId} value={c.spaceId}>{c.title}</option>)}
              </select>
            </label>
            <label className="sh-opt">
              <input type="checkbox" checked={choice.confirmed}
                onChange={(e) => setChoice({ kind: "replace", spaceId: target, confirmed: e.target.checked })} />
              <span>I understand this removes the current content and my progress in that course.</span>
            </label>
          </div>
        )}
      </fieldset>
    </>
  );
}
