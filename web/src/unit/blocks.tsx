// Block renderers for unit steps, in Study Hub markup (hub.css): .eq, .eq.work, .check, .code, .note, .warn, .cw, .tbl.
import { createContext, useContext, useEffect, useId, useMemo, useRef, useState } from "react";
import { api, ApiError, moduleApi, type AnswerResult } from "../lib/api";
import type { Block, ExerciseResult, PublicExercise, PublicQuestion } from "../lib/module";
import { tokenize } from "../lib/highlight";
import { CodeLines, CopyButton, WrapToggle, linesLabel, Toks, useOverflowCue, useWrapPref } from "./code";
import { displayCode, remapLines, unescapeFlat } from "../lib/codeformat";
import { Md, mdHtml, texHtml, texToSpeech } from "./md";
import { MdTable, VisualView } from "./visuals";
import { ExperienceView } from "../experiences/Experience";
import { MathBuzzQuizBlock, MathBuzzWidgetBlock } from "../mathbuzz/UnitBlocks";

const cleanId = (s: string) => s.replace(/[^A-Za-z0-9_-]/g, "");
const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));
const store = {
  get(k: string): string | null { try { return localStorage.getItem(`la:${k}`); } catch { return null; } },
  set(k: string, v: string) { try { localStorage.setItem(`la:${k}`, v); } catch { /* storage unavailable */ } },
};
export { store as unitStore };

// ---------------------------------------------------------------- equation & worked example
function Equation({ b }: { b: Block }) {
  const say = b.say || (b.tex ? texToSpeech(b.tex) : "");
  return (
    <>
      <div className="eq" data-say={say || undefined} dangerouslySetInnerHTML={{ __html: texHtml(b.tex ?? "") }} />
      {b.terms?.length ? (
        <div className="eq-terms">
          <p className="small mute">Read it piece by piece:</p>
          <ul>{b.terms.map((t, i) => <li key={i}><b dangerouslySetInnerHTML={{ __html: mdHtml(t.term, true) }} />: <span dangerouslySetInnerHTML={{ __html: mdHtml(t.meaning, true) }} /></li>)}</ul>
        </div>
      ) : null}
    </>
  );
}

function Worked({ b }: { b: Block }) {
  const html = (b.text ? mdHtml(b.text, true) : "") + (b.tex ? texHtml(b.tex) : "");
  return <div className="eq work" data-say={b.say || undefined} dangerouslySetInnerHTML={{ __html: html }} />;
}

// ---------------------------------------------------------------- check questions (Study Hub .check + learner.js confidence)
const CONF: [number, string][] = [[1, "Unsure"], [2, "Fairly sure"], [3, "Certain"]];
const LEVEL_WORD: Record<string, string> = { correct: "Right.", partial: "Partly right.", incorrect: "Not quite." };

/** Earlier answers and exercise results for this unit (from UnitDetail), so a reload shows them. */
export const PriorContext = createContext<{ answers: Record<string, AnswerResult>; exercises: Record<string, ExerciseResult> }>({ answers: {}, exercises: {} });

export function Check({ q, number, onResult }: { q: PublicQuestion; number?: number; onResult?: (r: AnswerResult) => void }) {
  const id = cleanId(useId());
  const [conf, setConf] = useState(0);
  const [chosen, setChosen] = useState<number | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const prior = useContext(PriorContext).answers[q.id] ?? null;
  const [result, setResult] = useState<AnswerResult | null>(prior);
  const [error, setError] = useState("");
  const [locked, setLocked] = useState(false);
  const [hint, setHint] = useState("");
  const [hints, setHints] = useState(0);
  const [graded, setGraded] = useState(false);
  const t0 = useRef(0);
  useEffect(() => { t0.current = Date.now(); }, []);

  const submit = async (response: string) => {
    if (busy || locked || result) return;
    setBusy(true); setError("");
    try {
      const r = await api.answer(q.id, response, conf || null, hints, Math.max(0, Date.now() - t0.current));
      setResult(r);
      onResult?.(r);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) { setLocked(true); setError("Already answered: your first answer counts."); }
      else { setChosen(null); setError(`That answer could not be checked: ${errText(e)}`); }
    } finally { setBusy(false); }
  };
  const getHint = async () => {
    try { const h = await api.hint(q.id); setHint(h.hint); setHints((n) => n + 1); } catch (e) { setHint(`No hint available: ${errText(e)}`); }
  };
  const selfGrade = async (level: "correct" | "partial" | "incorrect") => {
    if (!result) return;
    try { const r = await api.selfGrade(result.attempt_id, level); setResult({ ...r, uncertain: false }); setGraded(true); onResult?.(r); }
    catch (e) { setError(`Could not save your grade: ${errText(e)}`); }
  };

  const correctIdx = result && q.type === "mcq" ? q.options.findIndex((o) => o.trim() === String(result.correct_answer ?? "").trim()) : -1;
  const done = !!result || locked;
  const fbParts: string[] = [];
  if (result) {
    const fb = (result.feedback ?? "").trim();
    if (!/^(correct|right|not quite|partly)/i.test(fb)) fbParts.push(`**${LEVEL_WORD[result.level] ?? ""}**`);
    if (fb) fbParts.push(fb);
    if (result.explanation) fbParts.push(result.explanation);
    if (result.misconception && !fb.includes(result.misconception)) fbParts.push(`This answer often comes from a common mix-up: ${result.misconception}.`);
    if (result.level !== "correct" && q.type !== "mcq" && result.correct_answer && !result.uncertain) fbParts.push(`Expected: ${result.correct_answer}`);
  }
  const hyper = !!result && result.level === "incorrect" && (conf === 3 || !!result.learning?.hypercorrection);

  return (
    <div className="check" data-qid={q.id}>
      <p className="q-prompt">{number ? `${number}. ` : ""}<span dangerouslySetInnerHTML={{ __html: mdHtml(q.prompt, true) }} /></p>
      <div className="lm-conf noread" role="group" aria-label="How sure are you?">
        <span className="small mute">How sure are you?</span>
        {CONF.map(([v, l]) => <button key={v} type="button" aria-pressed={conf === v} disabled={done} onClick={() => setConf(v)}>{l}</button>)}
        {q.has_hint && !done ? <button type="button" className="q-hintbtn" onClick={getHint}>{hint ? "Another hint" : "Hint"}</button> : null}
      </div>
      {hint ? <div className="note noread" role="note"><b>Hint: </b><span dangerouslySetInnerHTML={{ __html: mdHtml(hint, true) }} /></div> : null}
      {q.type === "mcq" ? (
        <div className="opts" role="group" aria-label="Answer options">
          {q.options.map((o, i) => {
            const cls = result ? (i === chosen ? (result.level === "correct" ? "ok" : "no") : i === correctIdx ? "ok" : "") : "";
            return (
              <button key={i} type="button" className={cls || undefined} aria-disabled={done || busy} aria-pressed={chosen === i}
                onClick={() => { if (done || busy) return; setChosen(i); void submit(String(i)); }}>
                <span dangerouslySetInnerHTML={{ __html: mdHtml(o, true) }} />
              </button>
            );
          })}
        </div>
      ) : (
        <form className="row q-input noread" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void submit(text.trim()); }}>
          <label className="sr" htmlFor={`${id}-a`}>Your answer</label>
          {q.type === "numeric"
            ? <input id={`${id}-a`} type="text" inputMode="decimal" autoComplete="off" value={text} disabled={done} placeholder="Your answer" onChange={(e) => setText(e.target.value)} />
            : <textarea id={`${id}-a`} className="q-short" value={text} disabled={done} placeholder="Answer in a sentence or two" onChange={(e) => setText(e.target.value)} />}
          <button type="submit" className="pri" disabled={done || busy || !text.trim()} aria-busy={busy}>{busy ? "Checking…" : "Check"}</button>
        </form>
      )}
      <div className="fb" role="status" aria-live="polite">
        {busy && q.type === "mcq" ? <span className="small mute">Checking…</span> : null}
        {fbParts.length ? <span dangerouslySetInnerHTML={{ __html: mdHtml(fbParts.join(" "), true) }} /> : null}
        {result?.points?.length ? <ul className="q-points small">{result.points.map((p, i) => <li key={i} className={p.met ? "met" : "miss"}><span aria-hidden="true">{p.met ? "✓" : "✗"}</span> <span className="sr">{p.met ? "Included:" : "Missing:"}</span> {p.point}</li>)}</ul> : null}
        {error ? <span className="small q-err">{error}</span> : null}
      </div>
      {result?.uncertain && !graded ? (
        <div className="msg noread q-self">
          <p className="small" style={{ margin: "0 0 6px" }}>The checker is not sure about this one. Compare with the model answer: <span dangerouslySetInnerHTML={{ __html: mdHtml(String(result.correct_answer ?? ""), true) }} /></p>
          <div className="lm-conf"><span className="small mute">How did you do?</span>
            <button type="button" onClick={() => selfGrade("correct")}>I got it right</button>
            <button type="button" onClick={() => selfGrade("partial")}>Partly</button>
            <button type="button" onClick={() => selfGrade("incorrect")}>I got it wrong</button>
          </div>
        </div>
      ) : null}
      {hyper ? <p className="note noread">Confident and wrong: the easiest kind to fix now. Re-read the step, then say the right answer aloud.</p> : null}
    </div>
  );
}

// ---------------------------------------------------------------- code block with notes
function CodeBlock({ b }: { b: Block }) {
  const [active, setActive] = useState<number[] | null>(null);
  const [wrap, setWrap] = useWrapPref();
  const hl = useMemo(() => new Set(b.highlight ?? []), [b.highlight]);
  const on = useMemo(() => new Set(active ?? []), [active]);
  const shown = useMemo(() => displayCode(b.code ?? "", b.lang), [b.code, b.lang]);
  const notes = b.notes ?? [];
  const numbers = notes.length > 0 || hl.size > 0;
  const title = b.title || b.lang || "code";
  return (
    <div className="code" data-lang={b.lang} data-say={b.say || undefined}>
      <div className="ch"><b>{title}</b><WrapToggle wrap={wrap} onChange={setWrap} /><CopyButton text={shown.code} /></div>
      <CodeLines code={b.code ?? ""} lang={b.lang} hl={hl} on={on} dim={on.size > 0} numbers={numbers} wrap={wrap} label={`${title}, code`} />
      {notes.length ? (
        <ol className="code-notes">
          {notes.map((n, i) => (
            <li key={i} tabIndex={0} className={active === n.lines ? "on" : undefined}
              onMouseEnter={() => setActive(n.lines)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(n.lines)} onBlur={() => setActive(null)}>
              <b>{linesLabel(remapLines(n.lines, shown))}</b> <span dangerouslySetInnerHTML={{ __html: mdHtml(n.text, true) }} />
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------- code editor (exercises)
const INDENT = "    ";
function insert(ta: HTMLTextAreaElement, text: string, onChange: (v: string) => void, selectFrom?: number, selectTo?: number) {
  ta.focus();
  let ok = false;
  try { ok = document.execCommand("insertText", false, text); } catch { ok = false; }
  if (!ok) {
    const v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    const next = v.slice(0, s) + text + v.slice(e);
    onChange(next);
    const caret = s + text.length;
    requestAnimationFrame(() => { ta.selectionStart = selectFrom ?? caret; ta.selectionEnd = selectTo ?? caret; });
    return;
  }
  if (selectFrom !== undefined) { ta.selectionStart = selectFrom; ta.selectionEnd = selectTo ?? selectFrom; }
}

export function CodeEditor({ value, onChange, lang, label, id }: { value: string; onChange: (v: string) => void; lang: string; label: string; id: string }) {
  const ta = useRef<HTMLTextAreaElement>(null);
  const pre = useRef<HTMLPreElement>(null);
  const gut = useRef<HTMLDivElement>(null);
  const escaped = useRef(false);
  const [wrap, setWrap] = useWrapPref();
  const lines = value.split("\n");
  const rows = Math.max(6, Math.min(26, lines.length + 1));
  const toks = useMemo(() => tokenize(value, lang), [value, lang]);
  const cue = useOverflowCue(ta, [value, wrap]);
  //the highlight layer and the line numbers follow the textarea, which is the only part that scrolls
  const sync = () => {
    const t = ta.current;
    if (!t) {
      return;
    }
    if (pre.current) {
      pre.current.scrollTop = t.scrollTop;
      pre.current.scrollLeft = t.scrollLeft;
    }
    if (gut.current) {
      gut.current.scrollTop = t.scrollTop;
    }
  };
  useEffect(sync, [value, wrap]);
  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    const t = e.currentTarget;
    if (e.key === "Escape") { escaped.current = true; return; }
    if (e.key === "Tab" && escaped.current) { escaped.current = false; return; } // let focus move on
    escaped.current = false;
    const v = t.value, s = t.selectionStart, en = t.selectionEnd;
    const lineStart = v.lastIndexOf("\n", s - 1) + 1;
    if (e.key === "Tab" && !e.altKey && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      const multi = v.slice(s, en).includes("\n");
      if (!multi && !e.shiftKey) { insert(t, INDENT, onChange); return; }
      // indent or dedent every selected line
      const endLine = v.indexOf("\n", en - (en > s && v[en - 1] === "\n" ? 1 : 0));
      const blockEnd = endLine < 0 ? v.length : endLine;
      const block = v.slice(lineStart, blockEnd);
      const changed = block.split("\n").map((l) => (e.shiftKey ? l.replace(/^( {1,4}|\t)/, "") : INDENT + l)).join("\n");
      t.selectionStart = lineStart; t.selectionEnd = blockEnd;
      if (multi) insert(t, changed, onChange, lineStart, lineStart + changed.length);
      else { const caret = Math.max(lineStart, s + changed.length - block.length); insert(t, changed, onChange, caret, caret); }
      return;
    }
    if (e.key === "Enter" && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const cur = v.slice(lineStart, s);
      const lead = /^[ \t]*/.exec(cur)?.[0] ?? "";
      const opens = /[:{([]\s*$/.test(cur) && (lang !== "matlab");
      const opensM = lang === "matlab" && /^\s*(function|if|for|while|switch|try|else|elseif|case|otherwise)\b/.test(cur);
      e.preventDefault();
      insert(t, "\n" + lead + (opens || opensM ? INDENT : ""), onChange);
    }
  };
  return (
    <>
      <div className="ed-bar"><WrapToggle wrap={wrap} onChange={setWrap} /></div>
      <div className={`ed${wrap ? " wrap" : ""}`} style={{ ["--rows" as string]: rows }}>
        {wrap ? null : <div className="ed-gutter" ref={gut} aria-hidden="true">{lines.map((_, i) => <span key={i}>{i + 1}</span>)}</div>}
        <div className="ed-area" data-ovf={cue || undefined}>
          <pre className="ed-hl" ref={pre} aria-hidden="true"><code>{toks.map((l, i) => <span key={i} className="cl" data-n={wrap ? i + 1 : undefined}><Toks line={l} /></span>)}</code></pre>
          <textarea ref={ta} id={id} value={value} onChange={(e) => onChange(e.target.value)} onKeyDown={onKey} onScroll={sync}
            spellCheck={false} autoCapitalize="off" autoCorrect="off" autoComplete="off" wrap={wrap ? "soft" : "off"} aria-label={label} aria-describedby={`${id}-help`} />
          {cue.includes("r") ? <span className="cmore" aria-hidden="true">scroll →</span> : null}
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- exercise ("write it yourself")
export function Exercise({ x, onChanged }: { x: PublicExercise; onChanged?: () => void }) {
  const id = cleanId(useId());
  const key = `ex:${x.id}`;
  const [code, setCode] = useState(() => store.get(key) ?? unescapeFlat(x.starter, x.lang));
  const [busy, setBusy] = useState<"" | "check" | "hint" | "solution">("");
  const [result, setResult] = useState<ExerciseResult | null>(useContext(PriorContext).exercises[x.id] ?? null);
  const [hint, setHint] = useState("");
  const [solution, setSolution] = useState<{ solution: string; explanation: string } | null>(null);
  const [error, setError] = useState("");
  const [confirmReset, setConfirmReset] = useState(false);
  useEffect(() => { store.set(key, code); }, [key, code]);
  const check = async () => {
    setBusy("check"); setError("");
    try { const r = await moduleApi.checkExercise(x.id, code); setResult(r); onChanged?.(); }
    catch (e) { setError(`Your code could not be checked: ${errText(e)}`); }
    finally { setBusy(""); }
  };
  const getHint = async () => {
    setBusy("hint");
    try { setHint((await moduleApi.exerciseHint(x.id)).hint); } catch (e) { setHint(`No hint available: ${errText(e)}`); } finally { setBusy(""); }
  };
  const getSolution = async () => {
    setBusy("solution");
    try { setSolution(await moduleApi.exerciseSolution(x.id)); } catch (e) { setError(`The solution is not available yet: ${errText(e)}`); } finally { setBusy(""); }
  };
  const reset = () => {
    if (!confirmReset) { setConfirmReset(true); window.setTimeout(() => setConfirmReset(false), 3500); return; }
    setConfirmReset(false); setCode(unescapeFlat(x.starter, x.lang)); setResult(null);
  };
  const solutionReady = !!result?.solution_available;
  const passedN = result ? result.tests.filter((t) => t.ok).length : 0;
  const head = result ? (result.passed ? "All checks passed." : result.level === "partial" ? "Partly there." : "Not yet.") : "";
  return (
    <div className="exercise noread" data-exercise={x.id}>
      <div className="ex-head">
        <Md as="b" inline text={x.title || "Write it yourself"} />
        <span className={`tag ${x.runnable ? "t1" : "t5"}`}>{x.runnable ? "Your code is run against tests" : "Checked by reading, not by running"}</span>
      </div>
      <Md text={x.prompt} />
      {x.test_names.length ? (
        <div className="ex-checks small"><span className="mute">The checks:</span>
          <ul>{x.test_names.map((t, i) => {
            const r = result?.tests.find((rt) => rt.name === t);
            return <li key={i} className={r ? (r.ok ? "ok" : "no") : undefined}>{r ? <span aria-hidden="true">{r.ok ? "✓ " : "✗ "}</span> : null}{r ? <span className="sr">{r.ok ? "Passed: " : "Failed: "}</span> : null}{t}</li>;
          })}</ul>
        </div>
      ) : null}
      <label className="small ex-label" htmlFor={`${id}-ed`}>Your code ({x.lang})</label>
      <CodeEditor id={`${id}-ed`} value={code} onChange={setCode} lang={x.lang} label={`Code editor, ${x.lang}`} />
      <p className="small mute ex-help" id={`${id}-ed-help`}>Tab indents, Shift+Tab removes an indent. Press Esc, then Tab, to leave the editor.</p>
      <div className="row ex-actions">
        <button type="button" className="pri" onClick={check} disabled={!!busy} aria-busy={busy === "check"}>{busy === "check" ? (x.runnable ? "Running the checks…" : "Reading your code…") : "Check my code"}</button>
        {x.has_hint ? <button type="button" onClick={getHint} disabled={!!busy}>{hint ? "Another hint" : "Hint"}</button> : null}
        <button type="button" onClick={getSolution} disabled={!solutionReady || !!busy} title={solutionReady ? undefined : "Unlocks after two attempts"}>Show solution</button>
        <button type="button" onClick={reset}>{confirmReset ? "Click again to reset" : "Reset"}</button>
        {!solutionReady ? <span className="small mute">The solution unlocks after two attempts.</span> : null}
      </div>
      {hint ? <div className="note" role="note"><b>Hint: </b><span dangerouslySetInnerHTML={{ __html: mdHtml(hint, true) }} /></div> : null}
      {error ? <div className="msg no" role="alert">{error}</div> : null}
      <div role="status" aria-live="polite">
        {result ? (
          <div className={`msg ${result.passed ? "ok" : "no"} ex-result`}>
            <p style={{ margin: "0 0 4px" }}><b>{head}</b> {result.tests.length ? `${passedN} of ${result.tests.length} checks passed. ` : ""}
              <span className="small mute">{result.ran ? `Attempt ${result.attempt}: your code was run.` : `Attempt ${result.attempt}: checked by reading your code, not by running it.`}</span></p>
            {result.tests.length ? (
              <ul className="ex-tests">{result.tests.map((t, i) => (
                <li key={i} className={t.ok ? "ok" : "no"}><span className="ex-mark" aria-hidden="true">{t.ok ? "✓" : "✗"}</span><span className="sr">{t.ok ? "Passed:" : "Failed:"}</span> {t.name}{t.output ? <pre className="plain">{t.output}</pre> : null}</li>
              ))}</ul>
            ) : null}
            {result.error ? <pre className="plain ex-err">{result.error}</pre> : null}
            {result.feedback ? <Md text={result.feedback} /> : null}
            {result.misconception ? <p className="small" style={{ margin: 0 }}><b>Likely misconception:</b> {result.misconception}</p> : null}
          </div>
        ) : null}
      </div>
      {solution ? (
        <div className="ex-solution">
          <div className="code" data-lang={x.lang}>
            <div className="ch"><b>Reference solution</b><CopyButton text={displayCode(solution.solution, x.lang).code} /></div>
            <CodeLines code={solution.solution} lang={x.lang} numbers label="Reference solution" />
          </div>
          {solution.explanation ? <Md text={solution.explanation} /> : null}
        </div>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------- dispatcher
export function BlockView({ b, onChanged }: { b: Block; onChanged?: () => void }) {
  switch (b.type) {
    case "md": return <Md text={b.text} />;
    case "equation": return <Equation b={b} />;
    case "worked": return <Worked b={b} />;
    case "check": return b.question ? <Check q={b.question} onResult={() => onChanged?.()} /> : null;
    case "code": return <CodeBlock b={b} />;
    case "note": return <Md className="note" text={b.text} />;
    case "warn": return <Md className="warn" text={b.text} />;
    case "goal": return <div className="cw"><b dangerouslySetInnerHTML={{ __html: mdHtml(b.title || "Goal link", true) }} /><Md text={b.text} /></div>;
    case "table": return <MdTable columns={b.columns} rows={b.rows} />;
    case "visual": return b.visual ? <VisualView v={b.visual} place="inline" /> : null;
    case "exercise": return b.exercise ? <Exercise x={b.exercise} onChanged={onChanged} /> : null;
    case "experience": return b.experience ? <ExperienceView e={b.experience} /> : null;
    case "mathbuzz-widget": return b.skill ? <MathBuzzWidgetBlock skillId={b.skill} /> : null;
    case "mathbuzz-quiz": return b.skill ? <MathBuzzQuizBlock skillId={b.skill} /> : null;
    default: return b.text ? <Md text={b.text} /> : null;
  }
}

/** The step's content as text for the tutor (markdown, $maths$ and code kept as written). */
export function blocksText(blocks: Block[]): string {
  return blocks.map((b) => {
    switch (b.type) {
      case "equation": return `$$${b.tex ?? ""}$$${b.say ? `\n(${b.say})` : ""}`;
      case "worked": return `Worked example: ${b.text ?? ""}${b.tex ? ` $$${b.tex}$$` : ""}`;
      case "check": return b.question ? `Quick check: ${b.question.prompt}${b.question.options.length ? "\n" + b.question.options.map((o, i) => `${String.fromCharCode(65 + i)}. ${o}`).join("\n") : ""}` : "";
      case "code": return `\`\`\`${b.lang ?? ""}\n${b.code ?? ""}\n\`\`\`${(b.notes ?? []).map((n) => `\n${linesLabel(n.lines)}: ${n.text}`).join("")}`;
      case "goal": return `${b.title ?? "Goal"}: ${b.text ?? ""}`;
      case "table": return [b.columns ?? [], ...(b.rows ?? [])].map((r) => r.join(" | ")).join("\n");
      case "visual": return b.visual ? `[Figure: ${b.visual.title}]` : "";
      case "exercise": return b.exercise ? `Exercise: ${b.exercise.title}\n${b.exercise.prompt}` : "";
      case "experience": return b.experience ? `Interactive (${b.experience.kind}): ${b.experience.ask ?? ""}` : "";
      case "mathbuzz-widget": return `Interactive widget for the skill ${b.skill ?? ""}`;
      case "mathbuzz-quiz": return `Short quiz for the skill ${b.skill ?? ""}`;
      default: return b.text ?? "";
    }
  }).filter(Boolean).join("\n\n");
}
