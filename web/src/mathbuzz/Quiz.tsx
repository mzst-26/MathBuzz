// The 3-question test after the widget: check, hint (with model caption), show answer after 2 wrong tries.
import { useState } from "react";
import { mb, type PathItem, type Question } from "./api";
import { useLang, type Key } from "./i18n";
import { M } from "./Math";

interface Hint { hint: string; model: string; ms: number; source?: string; prereq?: { skill: string; title: string } }
/** Wrong answers in a row across questions; a correct answer resets it. */
export const NUDGE_AT = 3;
export const nextStreak = (streak: number, correct: boolean) => (correct ? 0 : streak + 1);
export const shouldNudge = (streak: number) => streak >= NUDGE_AT;
interface Fb { ok: boolean | null; hint?: Hint; answer?: string; steps?: string[] }

function FeedbackCard({ fb, t, rate }: { fb: Fb; t: (k: Key) => string; rate?: (helpful: boolean) => void }) {
  const [rated, setRated] = useState(false);
  const kind = fb.answer !== undefined ? "ans" : fb.ok ? "ok" : fb.ok === false ? "no" : "hint";
  return (
    <div className="mb-fbcard" data-kind={kind} aria-live="polite">
      {fb.ok !== null && fb.answer === undefined && <p className="mb-verdict">{fb.ok ? `✓ ${t("right")}` : `✗ ${t("wrong")}`}</p>}
      {fb.answer !== undefined && <p className="mb-verdict">{t("answerWas")}: <M tex={`$${fb.answer}$`} /></p>}
      {fb.hint && <div className="mb-fbsec"><b>{t("hint")}</b><p><M tex={fb.hint.hint} /></p><small>{fb.hint.model} · {fb.hint.ms} ms</small>
        {fb.hint.prereq && <small className="mb-prereq"> · {t("shakyOn")}: {fb.hint.prereq.title}</small>}
        {fb.hint.source === "model" && rate && (rated ? <p className="mb-thanks">{t("thanks")}</p>
          : <p className="mb-rate"><span>{t("helpfulQ")}</span> <button type="button" aria-label={t("helpfulYes")} onClick={() => { setRated(true); rate(true); }}>👍</button> <button type="button" aria-label={t("helpfulNo")} onClick={() => { setRated(true); rate(false); }}>👎</button></p>)}</div>}
      {!!fb.steps?.length && <div className="mb-fbsec"><b>{t("howTo")}</b><ol>{fb.steps.map((x, i) => <li key={i}><M tex={x} /></li>)}</ol></div>}
    </div>
  );
}
export const ANSWER_EVT = "mb:answer";

export function Quiz({ skillId, onDone }: { skillId: string; onDone: (mastery: number | null, next: PathItem | null) => void }) {
  const { lang, t } = useLang();
  const [qs, setQs] = useState<Question[] | null>(null);
  const [i, setI] = useState(0);
  const [val, setVal] = useState("");
  const [wrong, setWrong] = useState(0);
  const [ok, setOk] = useState<boolean | null>(null);
  const [hint, setHint] = useState<Hint | null>(null);
  const [shown, setShown] = useState<{ answer: string; steps?: string[] } | null>(null);
  const [steps, setSteps] = useState<string[] | undefined>();
  const [score, setScore] = useState(0);
  const [fin, setFin] = useState<{ m: number | null; next: PathItem | null } | null>(null);
  const [last, setLast] = useState<{ mastery: Record<string, number>; path: PathItem[] } | null>(null);
  const [streak, setStreak] = useState(0);
  const [refresher, setRefresher] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);

  const load = () => { setErr(false); mb.quiz(skillId, lang).then((r) => setQs(r.questions)).catch(() => setErr(true)); };
  if (!qs && !err && !busy) { setBusy(true); load(); }
  if (err) return <p className="mb-err">{t("error")} <button type="button" onClick={() => { setBusy(false); load(); }}>{t("retry")}</button></p>;
  if (!qs) return <p className="mb-dim">{t("loading")}</p>;
  // an estimate is not a score: with no right answers the bar stays empty
  const shownM = fin && fin.m !== null ? (score === 0 ? 0 : fin.m) : null;
  if (fin) return (
    <div className="mb-finish">
      <h3>{t("done")}</h3>
      <p>{t("score")}: <b>{score}/{qs.length}</b>{shownM !== null && <> · {t("newMastery")}: <b>{Math.round(shownM * 100)}%</b></>}</p>
      {shownM !== null && <div className="mb-mastery big"><i style={{ width: `${Math.round(shownM * 100)}%` }} /></div>}
      <p>{fin.next ? <button type="button" className="la-btn pri" onClick={() => onDone(fin.m, fin.next)}>{t("nextOnPath")}: {fin.next.title}</button>
        : <button type="button" className="la-btn pri" onClick={() => onDone(fin.m, null)}>{t("backToPath")}</button>}</p>
    </div>
  );
  const q = qs[i];
  if (!q) return null;

  const submit = async () => {
    if (!val.trim() || ok) return;
    const r = await mb.check(q.id, val.trim(), lang).catch(() => null);
    if (!r) { setErr(true); return; }
    window.dispatchEvent(new Event(ANSWER_EVT));
    setOk(r.correct); setLast(r); setSteps(r.steps);
    if (r.correct) setScore((s) => s + 1); else setWrong((w) => w + 1);
    setStreak((n) => nextStreak(n, r.correct));
  };
  const next = () => {
    if (i + 1 < qs.length) { setI(i + 1); setVal(""); setWrong(0); setOk(null); setHint(null); setShown(null); setSteps(undefined); setRefresher(null); return; }
    const m = last ? last.mastery[skillId] ?? null : null;
    setFin({ m, next: last?.path.find((p) => p.status === "next") ?? null });
  };
  const askHint = async () => { const h = await mb.hint(q.id, val, lang).catch(() => null); if (h) setHint(h); };
  const reveal = async () => { const a = await mb.reveal(q.id, lang).catch(() => null); if (a) setShown(a); };
  const review = async () => {
    const r = await mb.skills(lang).catch(() => null);
    const idea = r?.skills.find((s) => s.id === skillId)?.idea;
    if (idea) setRefresher(idea);
  };
  const example = async () => { setStreak(0); await reveal(); };

  return (
    <div className="mb-quiz">
      <p className="mb-count">{t("question")} {i + 1} / {qs.length}</p>
      <div className="mb-q small"><M tex={q.prompt} /></div>
      <form className="mb-ans" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <input value={val} onChange={(e) => { setVal(e.target.value); if (ok === false) setOk(null); }} placeholder={t("answerPh")} aria-label={t("answerPh")} autoComplete="off" spellCheck={false} disabled={ok === true} />
        {ok ? <button type="button" className="la-btn pri" onClick={next} autoFocus>{t("next")}</button> : <button type="submit" className="la-btn pri" disabled={!val.trim()}>{t("submit")}</button>}
      </form>
      <p className="mb-fmt">{t("fmtHint")}</p>
      <div className="mb-quizacts">
        {ok !== true && <button type="button" onClick={askHint}>{t("hint")}</button>}
        {ok !== true && wrong >= 2 && !shown && <button type="button" onClick={reveal}>{t("showAnswer")}</button>}
        {shown && <button type="button" onClick={next}>{t("next")}</button>}
      </div>
      {shouldNudge(streak) && ok !== true && (
        <div className="mb-nudge" role="status">
          <p>{t("toughOne")}</p>
          <div className="mb-quizacts">
            <button type="button" onClick={review}>{t("reviewIdea")}</button>
            {!shown && <button type="button" onClick={example}>{t("workedExample")}</button>}
            <button type="button" onClick={() => setStreak(0)}>{t("keepTrying")}</button>
          </div>
        </div>
      )}
      {refresher && <div className="mb-nudge"><b>{t("idea")}</b><p><M tex={refresher} /></p></div>}
      {(ok !== null || hint || shown) && <FeedbackCard t={t} rate={hint ? (helpful) => { void mb.hintFeedback(q.id, hint.hint, hint.model, helpful).catch(() => null); } : undefined} fb={{ ok, hint: hint ?? undefined, answer: shown?.answer, steps: shown ? shown.steps : ok ? steps : undefined }} />}
    </div>
  );
}
