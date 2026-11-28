// MathBuzz shell: header (language + Display), start screen, diagnostic, path, and the lesson route.
import { useCallback, useEffect, useState } from "react";
import { DisplayMenu } from "../module/Display";
import { navigate, paths } from "../module/router";
import { mb, type PathItem, type Skill, type State } from "./api";
import { Diagnostic } from "./Diagnostic";
import { useLang } from "./i18n";
import { Lesson } from "./Lesson";
import { PathView } from "./PathView";
import { TopicBox } from "./TopicBox";
import "./mathbuzz.css";

export function MathBuzzApp({ page, skillId, test }: { page: "start" | "diagnostic" | "path" | "learn"; skillId?: string; test?: boolean }) {
  const { lang, t, setLang } = useLang();
  const [picking, setPicking] = useState(false);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [saved, setSaved] = useState<State | null>(null);
  const [path, setPath] = useState<PathItem[]>([]);
  const [loaded, setLoaded] = useState(false);
  const goal = page === "diagnostic" ? new URLSearchParams(location.search).get("goal") : null;
  const [err, setErr] = useState(false);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => {
    let dead = false;
    setErr(false);
    mb.skills(lang).then((r) => !dead && setSkills(r.skills)).catch(() => !dead && setErr(true));
    mb.state(lang).then((s) => { if (!dead) { setSaved(s); if (s.path?.length) setPath(s.path); setLoaded(true); } }).catch(() => setLoaded(true));
    return () => { dead = true; };
  }, [lang, page]);

  const start = useCallback((id: string) => navigate(paths.learn(id)), []);
  const hasPath = !!saved?.path?.length || path.length > 0;
  void saved;

  return (
    <>
      <header className="hub-top la-apptop mb-top">
        <a className="brand" href="/">MathBuzz</a>
        <div className="crumbs">{skillId ? <a href="/path">{t("path")}</a> : null}</div>
        <nav className="la-topgroup" aria-label="MathBuzz">
          <div className="mb-lang" role="group" aria-label={t("lang")}>
            {(["en", "es"] as const).map((l) => <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)}>{l.toUpperCase()}</button>)}
          </div>
          <DisplayMenu />
        </nav>
      </header>
      <main id="main" className="mb-main">
        {page === "learn" && skillId ? <Lesson skillId={skillId} skills={skills} testing={!!test} />
          : err ? <div className="mb-center"><p className="mb-err">{t("error")}</p><button type="button" onClick={() => location.reload()}>{t("retry")}</button></div>
          : page === "diagnostic" ? <Diagnostic key={goal ?? ""} goal={goal} onBack={() => navigate(paths.mathbuzz())} onDone={(p) => { setPath(p); navigate(paths.mbpath()); }} />
          : page === "path" ? (!loaded ? <div className="mb-center"><p className="mb-dim">{t("loading")}</p></div>
            : path.length ? <><PathView path={path} skills={skills} onStart={start} onRedo={() => navigate(paths.mathbuzz())} /><TopicBox title={t("topicTitle")} /></>
            : <div className="mb-center"><p className="mb-dim">{t("allKnown")}</p><button type="button" onClick={() => navigate(paths.mathbuzz())}>{t("back")}</button></div>)
          : picking ? (
            <section className="mb-pick">
              <h1>{t("pickSkill")}</h1>
              <div className="mb-skillgrid">{skills.map((s) => <button key={s.id} type="button" className="mb-skillcard" onClick={() => navigate(paths.diagnostic(s.id))}><b>{s.title}</b><span>{s.idea}</span></button>)}</div>
              <p><button type="button" onClick={() => setPicking(false)}>{t("back")}</button></p>
            </section>
          ) : (
            <section className="mb-start">
              <h1>{t("tagline")}</h1>
              <div className="mb-choices">
                {hasPath && <button type="button" className="mb-choice cont" onClick={() => navigate(paths.mbpath())}><b>{t("cont")}</b><span>{t("contSub")}</span></button>}
                <button type="button" className="mb-choice" onClick={() => setPicking(true)}><b>{t("goalTitle")}</b><span>{t("goalSub")}</span></button>
                <button type="button" className="mb-choice" onClick={() => navigate(paths.diagnostic())}><b>{t("lostTitle")}</b><span>{t("lostSub")}</span></button>
              </div>
              <TopicBox title={t("topicTitle")} />
            </section>
          )}
      </main>
    </>
  );
}
