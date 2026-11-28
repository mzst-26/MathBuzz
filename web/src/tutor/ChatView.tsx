// The Chat view of the tutor: the log, quick action chips, the question box, Compare runs and "Draw it".
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import type { SourceRef } from "../lib/api";
import { docsApi, errText } from "../module/client";
import { Md } from "../module/context";
import type { AskContext } from "../unit/UnitPage";
import type { AskWithSelection } from "../unit/selection";
import { tutorApi, type ChartSpec, type Chip, type TutorEvent } from "./api";
import { CompareView, type CompareItem } from "./CompareView";
import { DrawIt } from "./DrawIt";
import { TutorProgress, type Progress } from "./TutorProgress";
import { ToolActions } from "./ToolActions";
import { FeedbackBar } from "./FeedbackBar";
import { DEFAULT_CHIPS, SEL_ACTIONS, drawFocus, nextQuizMode, quoteOf, type SelAction } from "./quickActions";

interface BotItem { id: number; kind: "bot"; text: string; sources?: SourceRef[]; error?: string; streaming?: boolean; messageId?: string | null; chart?: ChartSpec; progress?: Progress }
type Item = { id: number; kind: "me"; text: string } | { id: number; kind: "div"; text: string } | { id: number; kind: "saved"; text: string } | BotItem | CompareItem;

let n = 0;
const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";

export interface ChatProps {
  spaceId: string; about: AskContext | null; aboutKey: number; open: boolean; page: string;
  model: string; compare: boolean; compareOk: boolean; setStatus: (s: string) => void; onRated: () => void;
}

export function ChatView({ spaceId, about, aboutKey, open, page, model, compare, compareOk, setStatus, onRated }: ChatProps) {
  const [items, setItems] = useState<Item[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [quiz, setQuiz] = useState(false);
  const [chips, setChips] = useState<Chip[]>(DEFAULT_CHIPS);
  const abort = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const ta = useRef<HTMLTextAreaElement>(null);
  const lastQ = useRef("");
  const [dismissed, setDismissed] = useState(0);
  const [acts, setActs] = useState<boolean | null>(null);   // suggestions: open while the chat is empty, folded after (unless chosen)

  useEffect(() => { let live = true; tutorApi.quick(spaceId).then((r) => { if (live && r.chips.length) setChips(r.chips); }).catch(() => {}); return () => { live = false; }; }, [spaceId]);
  useEffect(() => {
    if (!aboutKey || !about) return;
    // one context marker at a time: pressing Ask on several steps in a row replaces the marker instead of stacking them
    setItems((l) => { const d: Item = { id: ++n, kind: "div", text: `Now about ${about.title}` }; return l.length && l[l.length - 1].kind === "div" ? [...l.slice(0, -1), d] : [...l, d]; });
    setTimeout(() => ta.current?.focus(), 30);
  }, [aboutKey]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (open) setTimeout(() => ta.current?.focus(), 30); }, [open]);
  useEffect(() => { log.current?.scrollTo?.({ top: log.current.scrollHeight }); }, [items]);
  useEffect(() => () => abort.current?.abort(), []);
  const update = (id: number, f: (it: Item) => Item) => setItems((l) => l.map((x) => (x.id === id ? f(x) : x)));
  const context = about ? `${about.title}\n\n${about.text}`.slice(0, 4000) : "";
  const step = about?.title.slice(0, 120) ?? "";
  // a selected part of the page: it is quoted above the box and goes with every question until it is dismissed
  const selected = dismissed === aboutKey ? null : (about as AskWithSelection | null)?.selection ?? null;

  const draw = useCallback(async (focus?: string) => {
    const bot: BotItem = { id: ++n, kind: "bot", text: "", streaming: true };
    setItems((l) => [...l, { id: ++n, kind: "me", text: "Draw it" }, bot]);
    setBusy(true); setStatus("Drawing…");
    try {
      const r = await tutorApi.draw(spaceId, { focus: focus || drawFocus(lastQ.current, about?.title), context, model, page, step });
      update(bot.id, (b) => ({ ...b, text: r.content, chart: r.spec, messageId: r.message_id, streaming: false }));
    } catch (e) {
      update(bot.id, (b) => ({ ...b, error: errText(e, "I couldn't draw that; try describing it more simply."), streaming: false }));
    } finally { setBusy(false); setStatus(""); }
  }, [spaceId, about, context, model, page, step]); // eslint-disable-line react-hooks/exhaustive-deps

  const improve = useCallback(async () => {
    if (!selected) return;
    setItems((l) => [...l, { id: ++n, kind: "me", text: "Improve this material" }]);
    let line = "Sent to the background improver. The better version appears when ready.";
    try { await tutorApi.improve(selected); } catch (e) { line = errText(e, "The improver could not take this request."); }
    setItems((l) => [...l, { id: ++n, kind: "saved", text: line }]);
  }, [selected]);

  const run = useCallback(async (q: string, chip: Chip | null, action = "") => {
    q = q.trim();
    if (!q || busy) return;
    if (chip?.kind === "draw") { void draw(); return; }
    const quizNow = nextQuizMode(quiz, chip);
    setQuiz(quizNow);
    if (!chip) lastQ.current = q;
    const both = compare && compareOk && !selected; // an answer about a selection comes from one model
    const target: BotItem | CompareItem = both ? { id: ++n, kind: "compare", a: "", b: "", side: null, streaming: true } : { id: ++n, kind: "bot", text: "", streaming: true };
    setItems((l) => [...l, { id: ++n, kind: "me", text: q }, target]);
    setText(""); setBusy(true); setStatus("");
    const ac = new AbortController(); abort.current = ac;
    const extra = { model, chip: chip?.id ?? null, page, step, mode: quizNow ? "quiz" as const : "guide" as const,
      selection: selected ? { ...selected, action } : null };
    const onEvent = (e: TutorEvent) => {
      if (e.type === "status") setStatus(e.text);
      else if (e.type === "stage") update(target.id, (b) => ({ ...b, progress: { stage: e.text, model: e.model ?? (b as BotItem).progress?.model, device: e.device ?? (b as BotItem).progress?.device } }));
      else if (e.type === "sources") update(target.id, (b) => ({ ...b, sources: e.sources }));
      else if (e.type === "memory_saved") {
        const line: Item = { id: ++n, kind: "saved", text: e.ok ? `Saved to memory: "${e.text}"` : "I could not save that to memory." };
        setItems((l) => { const i = l.findIndex((x) => x.id === target.id); return i < 0 ? [...l, line] : [...l.slice(0, i), line, ...l.slice(i)]; });
      } else if (e.type === "compare_side") update(target.id, (b) => ({ ...b, side: e.side }));
      else if (e.type === "token") {
        setStatus("");
        update(target.id, (x) => {
          if (x.kind === "compare") return e.side === "B" ? { ...x, b: x.b + e.text } : { ...x, a: x.a + e.text };
          return { ...(x as BotItem), text: (x as BotItem).text + e.text };
        });
      } else if (e.type === "done") {
        if ("memory_only" in e && e.memory_only) { setItems((l) => l.filter((x) => x.id !== target.id)); return; }
        update(target.id, (x) => {
          if (x.kind === "compare") return { ...x, streaming: false, compareId: "compare_id" in e ? e.compare_id : undefined };
          return { ...(x as BotItem), text: e.content || (x as BotItem).text, streaming: false, messageId: e.message_id };
        });
      } else if (e.type === "error") update(target.id, (b) => ({ ...b, error: e.text, streaming: false }));
    };
    try {
      if (both) await tutorApi.compare(spaceId, { text: q, concept_id: about?.conceptId ?? null, context, strategy: chip?.strategy ?? null, ...extra }, onEvent, ac.signal);
      else await tutorApi.ask(spaceId, q, about?.conceptId ?? null, context, extra, onEvent, ac.signal, chip?.strategy ?? null);
    } catch (err) {
      const stopped = isAbort(err);
      update(target.id, (x) => {
        if (x.kind === "compare") return { ...x, streaming: false, compareId: undefined, error: stopped ? "Stopped." : errText(err, "The tutor could not answer.") };
        const b = x as BotItem;
        return { ...b, streaming: false, error: stopped ? undefined : errText(err, "The tutor could not answer."), text: b.text + (stopped ? "\n\n*(stopped)*" : "") };
      });
    } finally {
      setItems((l) => l.map((x) => ((x.kind === "bot" || x.kind === "compare") && x.streaming ? { ...x, streaming: false } : x)));
      setBusy(false); setStatus(""); abort.current = null;
    }
  }, [about, busy, compare, compareOk, context, draw, model, page, quiz, selected, spaceId, step]); // eslint-disable-line react-hooks/exhaustive-deps

  const onSelAction = (id: SelAction, label: string) => {
    if (id === "draw") { void draw(selected?.text || selected?.specSummary); return; }
    if (id === "improve") { void improve(); return; }
    void run(label, null, id);
  };
  const submit = (e: FormEvent) => { e.preventDefault(); void run(text, null); };
  const cite = (item: BotItem, k: number) => {
    const el = document.getElementById(`tt-src-${item.id}-${k}`);
    if (el) { el.focus(); el.classList.add("flash"); setTimeout(() => el.classList.remove("flash"), 900); }
  };

  return (
    <>
      <div className="tt-log" ref={log} role="log" aria-live="polite">
        {!items.length && (
          <div className="tt-empty">
            <p><b>Ask about anything on the page.</b></p>
            <p className="small mute">Press <b>Ask</b> on a step, select text, or type. Answers cite your materials.</p>
          </div>
        )}
        {items.map((it) => {
          if (it.kind === "div") return <div key={it.id} className="tt-div">{it.text}</div>;
          if (it.kind === "saved") return <p key={it.id} className="tt-saved" role="status">{it.text}</p>;
          if (it.kind === "me") return <div key={it.id} className="tt-msg me"><span className="vh">You: </span><p>{it.text}</p></div>;
          if (it.kind === "compare") return <CompareView key={it.id} item={it} onVoted={onRated} />;
          return (
            <div key={it.id} className="tt-msg bot">
              <span className="vh">Tutor: </span>
              {it.chart && <DrawIt spec={it.chart} id={String(it.id)} />}
              <div className="tt-body" onClick={(e) => { const c = (e.target as HTMLElement).closest<HTMLElement>("[data-cite]"); if (c) cite(it, Number(c.dataset.cite)); }}>
                {it.text ? <Md text={it.text} citations={it.sources?.length ?? 0} /> : it.streaming && it.progress ? <TutorProgress progress={it.progress} /> : null}
              </div>
              {it.error && <p className="tt-stopped" role="alert">{it.error}</p>}
              {it.messageId && !it.streaming && !it.error ? <FeedbackBar spaceId={spaceId} messageId={it.messageId} text={it.text} onRated={onRated} /> : null}
              {!!it.sources?.length && !it.streaming && (
                <div className="la-srcs">
                  {it.sources.map((s, k) => (
                    <a key={k} id={`tt-src-${it.id}-${k + 1}`} className="la-src" href={docsApi.fileUrl(s.document_id, s.page)} target="_blank" rel="noopener noreferrer" title={s.excerpt}>
                      <b>{s.n ?? k + 1}</b> {s.label}{s.page ? ` · p. ${s.page}` : ""}
                    </a>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      {selected && (
        <>
          <div className="tt-selq" role="group" aria-label="Selected part of the page">
            <blockquote><span className="tt-selk">You selected {selected.kind === "text" ? "this text" : `this ${selected.kind}`}</span>{quoteOf(selected)}</blockquote>
            <button type="button" onClick={() => setDismissed(aboutKey)} aria-label="Stop asking about the selection">Clear</button>
          </div>
          <div className="tt-selact" role="group" aria-label="Actions on the selection">
            {SEL_ACTIONS.map((a) => <button key={a.id} type="button" disabled={busy} onClick={() => onSelAction(a.id, a.label)}>{a.label}</button>)}
          </div>
        </>
      )}
      {compare && compareOk && <p className="tt-saved tt-cmpnote" role="status">Compare is on: two models answer as A and B; pick the better one.</p>}
      {(() => {
        const showActs = acts ?? !items.some((x) => x.kind === "me");
        return (
          <div className="tt-actions" data-open={showActs ? "1" : "0"}>
            {items.some((x) => x.kind === "me") && (
              <button type="button" className="tt-actbtn" aria-expanded={showActs} aria-controls="tt-acts" onClick={() => setActs(!showActs)}>
                {showActs ? "Hide suggestions" : "Suggestions"}
              </button>
            )}
            <div id="tt-acts" hidden={!showActs}>
              <div className="tt-quick" role="group" aria-label="Quick actions">
                {chips.map((c) => <button key={c.id} type="button" disabled={busy} aria-pressed={c.kind === "quiz" ? quiz : undefined} onClick={() => run(c.label, c)}>{c.label}</button>)}
              </div>
              <ToolActions moduleId={spaceId} focus={about ? `${about.title}. ${about.text}`.slice(0, 600) : lastQ.current} disabled={busy} />
            </div>
          </div>
        );
      })()}
      <form className="tt-form" onSubmit={submit}>
        <label className="vh" htmlFor="tt-q">Your question</label>
        <textarea id="tt-q" ref={ta} value={text} rows={2} maxLength={1500} placeholder={selected ? "Ask about the selection…" : about ? "Ask about this step…" : "Ask a question…"} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void run(text, null); } }} />
        <div className="tt-btns">
          {busy ? <button type="button" onClick={() => abort.current?.abort()}>Stop</button> : <button type="submit" className="pri" disabled={!text.trim()}>Send</button>}
        </div>
      </form>
    </>
  );
}
