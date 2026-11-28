// MathBuzz shell: header (language + Display), start screen, diagnostic, path, and the lesson route.
import { useCallback, useEffect, useState } from "react";
import { DisplayMenu } from "../module/Display";
import { navigate, paths } from "../module/router";
import { mb, type PathItem, type Skill, type State } from "./api";
import { Diagnostic } from "./Diagnostic";
import { useLang } from "./i18n";
import { Lesson } from "./Lesson";
import { PathView } from "./PathView";
import "./mathbuzz.css";

type View = "start" | "pick" | "diag" | "path";

export function MathBuzzApp({ skillId }: { skillId?: string }) {
  const { lang, t, setLang } = useLang();
  const [view, setView] = useState<View>("start");
  const [skills, setSkills] = useState<Skill[]>([]);
  const [saved, setSaved] = useState<State | null>(null);
  const [path, setPath] = useState<PathItem[]>([]);
  const [goal, setGoal] = useState<string | null>(null);
  const [err, setErr] = useState(false);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => {
    let dead = false;
    setErr(false);
    mb.skills(lang).then((r) => !dead && setSkills(r.skills)).catch(() => !dead && setErr(true));
    mb.state(lang).then((s) => { if (!dead) { setSaved(s); if (s.path?.length) setPath(s.path); } }).catch(() => undefined);
    return () => { dead = true; };
  }, [lang]);

  const start = useCallback((id: string) => navigate(paths.learn(id)), []);
  const hasPath = !!saved?.path?.length || path.length > 0;

  return (
    <>
      <header className="hub-top la-apptop mb-top">
        <a className="brand" href="/">MathBuzz</a>
        <div className="crumbs">{skillId ? <a href="/">{t("path")}</a> : null}</div>
        <nav className="la-topgroup" aria-label="MathBuzz">
          <div className="mb-lang" role="group" aria-label={t("lang")}>
            {(["en", "es"] as const).map((l) => <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)}>{l.toUpperCase()}</button>)}
          </div>
          <DisplayMenu />
        </nav>
      </header>
      <main id="main" className="mb-main">
        {skillId ? <Lesson skillId={skillId} skills={skills} />
          : err ? <div className="mb-center"><p className="mb-err">{t("error")}</p><button type="button" onClick={() => location.reload()}>{t("retry")}</button></div>
          : view === "diag" ? <Diagnostic goal={goal} onBack={() => setView("start")} onDone={(p) => { setPath(p); setView("path"); }} />
          : view === "path" ? <PathView path={path} skills={skills} onStart={start} onRedo={() => setView("start")} />
          : view === "pick" ? (
            <section className="mb-pick">
              <h1>{t("pickSkill")}</h1>
              <div className="mb-skillgrid">{skills.map((s) => <button key={s.id} type="button" className="mb-skillcard" onClick={() => { setGoal(s.id); setView("diag"); }}><b>{s.title}</b><span>{s.idea}</span></button>)}</div>
              <p><button type="button" onClick={() => setView("start")}>{t("back")}</button></p>
            </section>
          ) : (
            <section className="mb-start">
              <h1>{t("tagline")}</h1>
              <div className="mb-choices">
                {hasPath && <button type="button" className="mb-choice cont" onClick={() => setView("path")}><b>{t("cont")}</b><span>{t("contSub")}</span></button>}
                <button type="button" className="mb-choice" onClick={() => setView("pick")}><b>{t("goalTitle")}</b><span>{t("goalSub")}</span></button>
                <button type="button" className="mb-choice" onClick={() => { setGoal(null); setView("diag"); }}><b>{t("lostTitle")}</b><span>{t("lostSub")}</span></button>
              </div>
            </section>
          )}
      </main>
    </>
  );
}
