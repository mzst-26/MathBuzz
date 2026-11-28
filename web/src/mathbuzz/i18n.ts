// All MathBuzz UI strings, English and Spanish. Skill/question text comes localised from the backend.
import { useEffect, useState } from "react";

export type Lang = "en" | "es";
export const en = {
  whatLearn: "What do you want to learn?", topicTitle: "Learn any maths topic",
  unsure: "Not sure where to start?", placement: "Take the 2-minute placement check", contFund: "Continue fundamentals", checkSkill: "Check a specific skill",
  yourModules: "Your modules", fundTitle: "Maths fundamentals", fundSub: "The core course. Start here if you're unsure.", unitsDone: "units studied",
  pickSkill: "Choose your goal skill", back: "Back",
  loading: "Loading…", error: "Something went wrong. Is the app running?", retry: "Try again",
  diagTitle: "Quick check", answerPh: "Your answer", check: "Check", of: "of", upTo: "up to",
  right: "Correct", correctOf: "correct", notTested: "not tested yet", notYet: "not yet", wrong: "Not quite", next: "Next", answerHint: "Press Enter to submit",
  yourPath: "Your path", known: "Known", knownN: "known skills", start: "Start", nextUp: "Next", later: "Later",
  mapView: "Map", routeView: "Route", redo: "Retake the check", allKnown: "You know everything on this path.",
  exportProgress: "Export progress", deleteProgress: "Delete progress", deleteConfirm: "Delete all your maths progress? This cannot be undone.",
  progressErr: "That did not work. Try again.",
  mastery: "Mastery", home: "Home", path: "Path",
  idea: "The idea", tryIt: "Try it", watch: "Watch", test: "Test yourself", startTest: "Start the test", question: "Question",
  hint: "Hint", showAnswer: "Show answer", answerWas: "Answer", tryAgain: "Try again", submit: "Submit",
  done: "Finished", score: "Correct", newMastery: "New mastery", nextOnPath: "Next on your path", backToPath: "Back to path",
  slider: "Slider", goalsLive: "Goals", keyPoints: "Key points", intercept: "y-intercept", vertex: "vertex", roots: "roots",
  fracOf: "of the whole", equivalent: "Equivalent fraction", jumps: "Jumps", start0: "Start", end0: "Lands on",
  study: "Study mode", studyReady: "Ready to study?", studySession: "Study session", len: "Session length", minutes: "min",
  silence: "Silence notifications", full: "Full screen", notNow: "Not now", pause: "Pause", resume: "Resume", end: "End",
  timesUp: "Time's up", contStudy: "Continue studying?", leftIn: "Ending in", seconds: "s", continue: "Continue", endSession: "End session",
  saved: "Session saved", studied: "Studied", quizzes: "Answers", focus: "Focus", good: "Good", fair: "Fair", low: "Low", short: "Too short",
  goalsTitle: "Targets — reach them by moving the sliders", target: "Target", reached: "reached", fmtHint: "Type 3/4, 0.75 or 2x+1 — any equivalent form works", howTo: "How to get there",
  doneBtn: "Done", dndFail: "Notifications could not be silenced.", model: "model", lang: "Language",
  shakyOn: "Built on", helpfulQ: "Was this hint helpful?", helpfulYes: "Helpful", helpfulNo: "Not helpful", thanks: "Thanks",
  toughOne: "Tough one. Want a quick refresher?", reviewIdea: "Review the idea", workedExample: "Show a worked example", keepTrying: "Keep trying",
} as const;
export type Key = keyof typeof en;
export const es: Record<Key, string> = {
  whatLearn: "¿Qué quieres aprender?", topicTitle: "Aprende cualquier tema de matemáticas",
  unsure: "¿No sabes por dónde empezar?", placement: "Haz el test de ubicación de 2 minutos", contFund: "Continuar fundamentos", checkSkill: "Revisar una habilidad concreta",
  yourModules: "Tus módulos", fundTitle: "Fundamentos de matemáticas", fundSub: "El curso base. Empieza aquí si no estás seguro.", unitsDone: "unidades estudiadas",
  pickSkill: "Elige tu habilidad meta", back: "Atrás",
  loading: "Cargando…", error: "Algo salió mal. ¿Está la app en marcha?", retry: "Reintentar",
  diagTitle: "Revisión rápida", answerPh: "Tu respuesta", check: "Comprobar", of: "de", upTo: "hasta",
  right: "Correcto", correctOf: "correctas", notTested: "aún sin evaluar", notYet: "aún no", wrong: "No del todo", next: "Siguiente", answerHint: "Pulsa Enter para enviar",
  yourPath: "Tu camino", known: "Sabido", knownN: "habilidades sabidas", start: "Empezar", nextUp: "Siguiente", later: "Después",
  mapView: "Mapa", routeView: "Ruta", redo: "Repetir la revisión", allKnown: "Dominas todo este camino.",
  exportProgress: "Exportar progreso", deleteProgress: "Borrar progreso", deleteConfirm: "¿Borrar todo tu progreso de matemáticas? No se puede deshacer.",
  progressErr: "No funcionó. Inténtalo de nuevo.",
  mastery: "Dominio", home: "Inicio", path: "Camino",
  idea: "La idea", tryIt: "Pruébalo", watch: "Mira", test: "Ponte a prueba", startTest: "Empezar el test", question: "Pregunta",
  hint: "Pista", showAnswer: "Ver respuesta", answerWas: "Respuesta", tryAgain: "Inténtalo de nuevo", submit: "Enviar",
  done: "Terminado", score: "Correctas", newMastery: "Nuevo dominio", nextOnPath: "Siguiente en tu camino", backToPath: "Volver al camino",
  slider: "Control", goalsLive: "Metas", keyPoints: "Puntos clave", intercept: "corte con y", vertex: "vértice", roots: "raíces",
  fracOf: "del total", equivalent: "Fracción equivalente", jumps: "Saltos", start0: "Inicio", end0: "Llega a",
  study: "Modo estudio", studyReady: "¿Listo para estudiar?", studySession: "Sesión de estudio", len: "Duración", minutes: "min",
  silence: "Silenciar notificaciones", full: "Pantalla completa", notNow: "Ahora no", pause: "Pausa", resume: "Seguir", end: "Fin",
  timesUp: "Se acabó el tiempo", contStudy: "¿Sigues estudiando?", leftIn: "Termina en", seconds: "s", continue: "Continuar", endSession: "Terminar sesión",
  saved: "Sesión guardada", studied: "Estudiado", quizzes: "Respuestas", focus: "Enfoque", good: "Bueno", fair: "Regular", low: "Bajo", short: "Muy corta",
  goalsTitle: "Objetivos — alcánzalos moviendo los controles", target: "Objetivo", reached: "alcanzados", fmtHint: "Escribe 3/4, 0.75 o 2x+1 — vale cualquier forma equivalente", howTo: "Cómo llegar",
  doneBtn: "Listo", dndFail: "No se pudieron silenciar las notificaciones.", model: "modelo", lang: "Idioma",
  shakyOn: "Basado en", helpfulQ: "¿Te ayudó esta pista?", helpfulYes: "Útil", helpfulNo: "No útil", thanks: "Gracias",
  toughOne: "Difícil, ¿verdad? ¿Quieres un repaso rápido?", reviewIdea: "Repasar la idea", workedExample: "Ver un ejemplo resuelto", keepTrying: "Seguir intentando",
};

const KEY = "mathbuzz:lang";
const EVT = "mathbuzz:lang";
export function getLang(): Lang {
  try { const v = localStorage.getItem(KEY); if (v === "en" || v === "es") return v; } catch { /* storage unavailable */ }
  return "en";
}
export function setLang(l: Lang): void {
  try { localStorage.setItem(KEY, l); } catch { /* storage unavailable */ }
  document.documentElement.lang = l;
  window.dispatchEvent(new Event(EVT));
}
export function tr(l: Lang, k: Key): string { return l === "es" ? es[k] : en[k]; }

/** The current language, a translator, and a setter; re-renders when the language changes. */
export function useLang() {
  const [lang, setL] = useState<Lang>(getLang);
  useEffect(() => { const on = () => setL(getLang()); window.addEventListener(EVT, on); return () => window.removeEventListener(EVT, on); }, []);
  return { lang, t: (k: Key) => tr(lang, k), setLang };
}
