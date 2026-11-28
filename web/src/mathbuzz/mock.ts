// A tiny offline mock of the MathBuzz API for development; off unless localStorage "mathbuzz:mock" = "1".
import type { CheckResult, DiagAnswer, DiagStart, HintResult, PathItem, Question, Skill, State } from "./api";
import type { Lang } from "./i18n";

const skills = (l: Lang): Skill[] => [
  { id: "fractions", title: l === "es" ? "Fracciones" : "Fractions", idea: l === "es" ? "Una fracción es una parte de un todo." : "A fraction is a part of a whole.", prereqs: [],
    widget: { kind: "fraction", num: 3, den: 4, maxDen: 12 }, tasks: [{ text: "Make 1/2 using 6 parts", target: { num: 3, den: 6 } }] },
  { id: "straight-lines", title: l === "es" ? "Rectas" : "Straight lines", idea: "y = mx + c: m is the steepness, c where it crosses the y-axis.", prereqs: ["fractions"],
    widget: { kind: "function", expr: "m*x+c", params: [{ name: "m", min: -5, max: 5, value: 1, step: 0.5 }, { name: "c", min: -5, max: 5, value: 0, step: 1 }], xmin: -6, xmax: 6, ymin: -8, ymax: 8, points: ["intercept", "roots"] },
    tasks: [{ text: "Make the gradient 2", target: { param: "m", value: 2 } }, { text: "Make it pass through (2, 5)", target: { passesThrough: [2, 5] } }] },
  { id: "negatives", title: l === "es" ? "Negativos" : "Negatives", idea: "Adding a negative moves you left.", prereqs: ["fractions"],
    widget: { kind: "numberline", min: -10, max: 10, a: 3, b: -5, op: "+" }, tasks: [{ text: "Land on -2", target: { result: -2 } }] },
];
const qs: Question[] = [1, 2, 3].map((i) => ({ id: `q${i}`, skill: "straight-lines", prompt: `What is $${i}+${i}$?`, kind: "number" }));
const path = (): PathItem[] => [{ skill: "fractions", title: "Fractions", p: 0.9, status: "known" }, { skill: "straight-lines", title: "Straight lines", p: 0.3, status: "next" }, { skill: "negatives", title: "Negatives", p: 0.1, status: "later" }];
const mastery = { fractions: 0.9, "straight-lines": 0.3, negatives: 0.1 };
let n = 0;
const wait = <T,>(v: T) => new Promise<T>((r) => setTimeout(() => r(v), 150));
export const mock = {
  skills: (l: Lang) => wait({ skills: skills(l) }),
  start: (_g: string | null): Promise<DiagStart> => { n = 0; return wait({ sessionId: "s", question: { id: "d0", skill: "fractions", prompt: "Simplify $\\frac{2}{4}$", kind: "expr" }, progress: { asked: 0, max: 15 } }); },
  answer: (_q: string, a: string): Promise<DiagAnswer> => { n++; const done = n >= 3; return wait({ correct: a.trim() === "1", done, progress: { asked: n, max: 15 },
    question: done ? undefined : { id: `d${n}`, skill: "fractions", prompt: `What is $${n}+0$?`, kind: "number" }, path: done ? path() : undefined, mastery: done ? mastery : undefined }); },
  state: (): Promise<State> => wait({ path: [], mastery: {}, goal: null }),
  quiz: (_s: string) => wait({ questions: qs }),
  check: (_q: string, a: string): Promise<CheckResult> => wait({ correct: a.trim() === "2", mastery, path: path() }),
  hint: (): Promise<HintResult> => wait({ hint: "Add the two numbers.", model: "mock", ms: 1, source: "canned" }),
  reveal: (_q: string) => wait({ answer: "2", steps: ["Add: $1+1$", "So $2$"] }),
};
