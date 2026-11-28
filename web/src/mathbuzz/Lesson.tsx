// A lesson: the one-sentence idea, the interactive widget, then the test; all inside study mode.
import { useState } from "react";
import { navigate, paths } from "../module/router";
import { FunctionWidget } from "./FunctionWidget";
import { useLang } from "./i18n";
import { M } from "./Math";
import { MathStudy } from "./MathStudy";
import { Quiz } from "./Quiz";
import { FractionWidget, NumberLineWidget } from "./SimpleWidgets";
import type { Skill } from "./api";

export function Lesson({ skillId, skills }: { skillId: string; skills: Skill[] }) {
  const { t } = useLang();
  const [testing, setTesting] = useState(false);
  const skill = skills.find((s) => s.id === skillId);
  if (!skill) return <div className="mb-center"><p className="mb-dim">{skills.length ? <a href="/">{t("backToPath")}</a> : t("loading")}</p></div>;
  const w = skill.widget;
  return (
    <article className="mb-lesson" key={skill.id}>
      <MathStudy title={skill.title} />
      <header className="mb-lessonhead"><p className="mb-k">{t("idea")}</p><h1>{skill.title}</h1><p className="mb-idea"><M tex={skill.idea} /></p></header>
      <h2 className="mb-h2">{t("tryIt")}</h2>
      {w.kind === "function" ? <FunctionWidget spec={w} tasks={skill.tasks} />
        : w.kind === "fraction" ? <FractionWidget spec={w} tasks={skill.tasks} />
        : <NumberLineWidget spec={w} tasks={skill.tasks} />}
      <h2 className="mb-h2">{t("test")}</h2>
      {testing ? <Quiz skillId={skill.id} onDone={(_m, next) => navigate(next ? paths.learn(next.skill) : paths.mathbuzz())} />
        : <p><button type="button" className="la-btn pri" onClick={() => setTesting(true)}>{t("startTest")}</button></p>}
    </article>
  );
}
