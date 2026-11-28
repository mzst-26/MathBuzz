// The two unit blocks of the built-in fundamentals module: the skill's widget and its graded quiz.
import { useEffect, useState } from "react";
import { mb, type Skill } from "./api";
import { useLang } from "./i18n";
import { SkillWidget } from "./Lesson";
import { Quiz } from "./Quiz";

export function MathBuzzWidgetBlock({ skillId }: { skillId: string }) {
  const { lang, t } = useLang();
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => { let on = true; setErr(false); mb.skills(lang).then((r) => on && setSkills(r.skills)).catch(() => on && setErr(true)); return () => { on = false; }; }, [lang]);
  const skill = skills?.find((s) => s.id === skillId);
  if (err) return <p className="mb-err">{t("error")}</p>;
  if (!skill) return <p className="mb-dim">{t("loading")}</p>;
  return <div className="mb-lesson"><SkillWidget skill={skill} /></div>;
}

export function MathBuzzQuizBlock({ skillId }: { skillId: string }) {
  const [done, setDone] = useState(0);
  // the quiz reports its end through onDone; here it just restarts on request instead of leaving the unit
  return <div className="mb-lesson" key={done}><Quiz skillId={skillId} onDone={() => setDone((n) => n + 1)} /></div>;
}
