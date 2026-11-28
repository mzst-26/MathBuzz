// A lesson: the one-sentence idea, the interactive widget, then the test; all inside study mode.
import { navigate, paths } from "../module/router";
import { FunctionWidget } from "./FunctionWidget";
import { useLang } from "./i18n";
import { M } from "./Math";
import { MathStudy } from "./MathStudy";
import { Quiz } from "./Quiz";
import { FractionWidget, NumberLineWidget } from "./SimpleWidgets";
import type { Skill } from "./api";

// Skills that have a pre-rendered Manim clip in web/public/mathbuzz/clips/<id>.mp4.
const CLIPS = ["straight-lines", "quadratics", "fractions", "linear-equations", "transformations", "exponentials", "negatives"];

/** The widget of a skill with its goals, shared by the lesson page and the unit block. */
export function SkillWidget({ skill }: { skill: Skill }) {
  const w = skill.widget;
  return w.kind === "function" ? <FunctionWidget spec={w} tasks={skill.tasks} />
    : w.kind === "fraction" ? <FractionWidget spec={w} tasks={skill.tasks} />
    : <NumberLineWidget spec={w} tasks={skill.tasks} />;
}

export function Lesson({ skillId, skills, testing }: { skillId: string; skills: Skill[]; testing: boolean }) {
  const { t } = useLang();
  const skill = skills.find((s) => s.id === skillId);
  if (!skill) return <div className="mb-center"><p className="mb-dim">{skills.length ? <a href="/">{t("backToPath")}</a> : t("loading")}</p></div>;
  return (
    <article className="mb-lesson" key={skill.id}>
      <MathStudy title={skill.title} />
      <header className="mb-lessonhead"><p className="mb-k">{t("idea")}</p><h1>{skill.title}</h1><p className="mb-idea"><M tex={skill.idea} /></p></header>
      {CLIPS.includes(skill.id) && (
        <section className="mb-clip">
          <h2 className="mb-h2">{t("watch")}</h2>
          <video controls muted playsInline preload="metadata" src={`/mathbuzz/clips/${skill.id}.mp4`} aria-label={`${t("watch")}: ${skill.title}`} />
        </section>
      )}
      <h2 className="mb-h2">{t("tryIt")}</h2>
      <SkillWidget skill={skill} />
      <h2 className="mb-h2">{t("test")}</h2>
      {testing ? <Quiz skillId={skill.id} onDone={(_m, next) => navigate(next ? paths.learn(next.skill) : paths.mbpath())} />
        : <p><button type="button" className="la-btn pri" onClick={() => navigate(paths.learn(skill.id, true))}>{t("startTest")}</button></p>}
    </article>
  );
}
