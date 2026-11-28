// The placement check: one question at a time, KaTeX prompt, one input, a slim progress bar, quick right/wrong.
import { useEffect, useRef, useState } from "react";
import { mb, type DiagStart, type PathItem, type Question } from "./api";
import { useLang } from "./i18n";
import { M } from "./Math";

export function Diagnostic({ goal, onDone, onBack }: { goal: string | null; onDone: (path: PathItem[], mastery: Record<string, number>) => void; onBack: () => void }) {
  const { lang, t } = useLang();
  const [sid, setSid] = useState("");
  const [q, setQ] = useState<Question | null>(null);
  const [prog, setProg] = useState({ asked: 0, max: 15 });
  const [val, setVal] = useState("");
  const [fb, setFb] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let dead = false;
    mb.start(goal, lang).then((r: DiagStart) => { if (dead) return; setSid(r.sessionId); setQ(r.question); setProg(r.progress); }).catch(() => !dead && setErr(t("error")));
    return () => { dead = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [goal]);
  useEffect(() => { input.current?.focus(); }, [q]);

  const submit = async () => {
    if (!q || busy || !val.trim()) return;
    setBusy(true);
    try {
      const r = await mb.answer(sid, q.id, val.trim());
      setFb(r.correct); setProg(r.progress);
      setTimeout(() => {
        setFb(null); setVal(""); setBusy(false);
        if (r.done) onDone(r.path ?? [], r.mastery ?? {});
        else if (r.question) setQ(r.question);
      }, 650);
    } catch { setErr(t("error")); setBusy(false); }
  };

  if (err) return <div className="mb-center"><p className="mb-err">{err}</p><button type="button" onClick={onBack}>{t("back")}</button></div>;
  if (!q) return <div className="mb-center"><p className="mb-dim">{t("loading")}</p></div>;
  return (
    <section className="mb-diag" aria-label={t("diagTitle")}>
      <div className="mb-prog" role="progressbar" aria-valuemin={0} aria-valuemax={prog.max} aria-valuenow={prog.asked}><i style={{ width: `${(prog.asked / prog.max) * 100}%` }} /></div>
      <p className="mb-count">{prog.asked} {t("of")} {t("upTo")} {prog.max}</p>
      <div className="mb-q" data-fb={fb === null ? undefined : fb ? "ok" : "no"}><M tex={q.prompt} /></div>
      <form onSubmit={(e) => { e.preventDefault(); void submit(); }} className="mb-ans">
        <input ref={input} value={val} onChange={(e) => setVal(e.target.value)} placeholder={t("answerPh")} aria-label={t("answerPh")} autoComplete="off" spellCheck={false} disabled={busy} />
        <button type="submit" className="la-btn pri" disabled={busy || !val.trim()}>{t("check")}</button>
      </form>
      <p className="mb-fmt">{t("fmtHint")}</p>
      <p className="mb-fb" aria-live="polite" data-fb={fb === null ? undefined : fb ? "ok" : "no"}>{fb === null ? t("answerHint") : fb ? `✓ ${t("right")}` : `✗ ${t("wrong")}`}</p>
    </section>
  );
}
