// Standalone preview of a unit page (web/unit-preview.html) for screenshots and manual testing, fully offline:
// window.fetch is replaced by a fake API so checks, ratings, explain-back and exercises work without the backend.
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/inter";
import "@fontsource/stix-two-text";
import "katex/dist/katex.min.css";
import "../styles/hub.css";
import { UnitPage, type AskContext } from "./UnitPage";
import { previewUnit } from "./preview-fixture";

// fontsource registers the variable fonts as "Newsreader Variable" / "Inter Variable"; hub.css asks for the plain names
document.documentElement.style.setProperty("--f-body", '"Newsreader Variable","STIX Two Text",Georgia,serif');
document.documentElement.style.setProperty("--f-head", '"Newsreader Variable","STIX Two Text",Georgia,serif');
document.documentElement.style.setProperty("--f-ui", '"Inter Variable",system-ui,sans-serif');
const qs = new URLSearchParams(location.search);
if (qs.get("theme") === "dark" || qs.get("theme") === "light") document.documentElement.setAttribute("data-theme", qs.get("theme")!);

// ---------------------------------------------------------------- fake API
const KEY: Record<string, { type: string; answer: number | string; explanation: string; wrong?: Record<number, string>; hint: string }> = {
  "q-fixture-1": { type: "mcq", answer: 1, explanation: "RL has no supervisor, only a scalar reward signal.", wrong: { 0: "confusing RL with supervised learning", 2: "confusing rewards with labels", 3: "thinking feedback only comes at the end" }, hint: "Think about what a supervisor would give, and what RL gets instead." },
  "q-fixture-2": { type: "numeric", answer: 3, explanation: "$G_0 = 2 + 0.5 \\times 0 + 0.25 \\times 4 = 3$.", hint: "Multiply the k-th reward by $\\gamma^k$, starting with $k = 0$." },
  "q-fixture-3": { type: "mcq", answer: 2, explanation: "Reinforcement learning maximises a reward signal.", wrong: { 0: "labels are not rewards", 1: "unsupervised learning has no feedback" }, hint: "" },
  "q-fixture-4": { type: "short", answer: "With γ = 1 the sum of infinitely many rewards can grow without limit; γ < 1 makes it a convergent geometric series, bounded by R_max / (1 − γ).", explanation: "", hint: "What happens to $1 + 1 + 1 + \\dots$ forever?" },
  "q-fixture-5": { type: "mcq", answer: 2, explanation: "Line 3 adds a fraction α of the error to Q(s, a).", wrong: { 0: "the target is computed, not applied", 1: "the error is measured, not applied" }, hint: "" },
};
const answered = new Set<string>();
let attempts = 0;
let exAttempts = 0;
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
function result(level: "correct" | "partial" | "incorrect", extra: Record<string, unknown>) {
  return { attempt_id: `att-${++attempts}`, score: level === "correct" ? 1 : level === "partial" ? 0.5 : 0, level, feedback: "", explanation: "", correct_answer: "", misconception: "", uncertain: false, learning: { mastery_before: 0.2, mastery_after: level === "correct" ? 0.35 : 0.15, event: null, hypercorrection: false, next: { kind: "learn", reason: "" } }, ...extra };
}
const realFetch = window.fetch.bind(window);
window.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
  const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  const path = new URL(url, location.href).pathname;
  if (!path.startsWith("/api/")) return realFetch(input, init);
  const body = init?.body && typeof init.body === "string" ? JSON.parse(init.body) : {};
  await wait(350);
  let m: RegExpMatchArray | null;
  if ((m = path.match(/^\/api\/questions\/([^/]+)\/answer$/))) {
    const k = KEY[m[1]];
    if (!k) return json({ detail: "Question not found" }, 404);
    if (answered.has(m[1])) return json({ detail: "This question has already been answered." }, 409);
    answered.add(m[1]);
    const conf = body.confidence as number | null;
    if (k.type === "mcq") {
      const i = Number(body.response);
      const ok = i === k.answer;
      const mis = ok ? "" : k.wrong?.[i] ?? "";
      const q = unit.page?.sections.flatMap((s) => [...(s.questions ?? []), ...s.steps.flatMap((st) => st.blocks.map((b) => b.question))]).find((x) => x?.id === m![1]);
      return json(result(ok ? "correct" : "incorrect", { feedback: ok ? "Correct." : `Not quite.${mis ? ` This option usually comes from: ${mis}.` : ""}`, explanation: k.explanation, correct_answer: q?.options[Number(k.answer)] ?? "", misconception: mis, learning: { mastery_before: 0.2, mastery_after: 0.3, event: null, hypercorrection: !ok && conf === 3, next: { kind: "learn", reason: "" } } }));
    }
    if (k.type === "numeric") {
      const v = parseFloat(String(body.response).replace(",", "."));
      const ok = Math.abs(v - Number(k.answer)) < 1e-6;
      return json(result(ok ? "correct" : "incorrect", { feedback: ok ? "Correct." : Number.isNaN(v) ? "I couldn't read a number in your answer." : "That's not the expected value.", explanation: k.explanation, correct_answer: String(k.answer) }));
    }
    return json({ ...result("partial", { feedback: "Your answer mentions the sum growing, but not why γ < 1 fixes it.", correct_answer: k.answer, points: [{ point: "the undiscounted sum can be infinite", met: true }, { point: "γ < 1 gives a convergent geometric series", met: false }] }), uncertain: true, learning: null });
  }
  if ((m = path.match(/^\/api\/questions\/([^/]+)\/hint$/))) return json({ hint: KEY[m[1]]?.hint || "Re-read the step above." });
  if ((m = path.match(/^\/api\/attempts\/([^/]+)\/self-grade$/))) return json(result(body.level, { feedback: "Thanks: your own grade has been recorded.", correct_answer: KEY["q-fixture-4"].answer }));
  if (path.match(/^\/api\/units\/[^/]+\/steps\/[^/]+\/rate$/)) return json({ ok: true });
  if ((m = path.match(/^\/api\/units\/[^/]+\/steps\/([^/]+)\/explain$/))) {
    const step = unit.page?.sections.flatMap((s) => s.steps).find((s) => s.id === m![1]);
    const text = String(body.text).toLowerCase();
    const ideas = step?.key_ideas ?? [];
    const found = ideas.filter((k) => k.toLowerCase().split(/\s+/).filter((w) => w.length > 3).some((w) => text.includes(w)));
    const missing = ideas.filter((k) => !found.includes(k));
    const verdict = found.length === ideas.length ? "correct" : found.length ? "partly" : "not_yet";
    return json({ ok: true, verdict, feedback: verdict === "correct" ? "That covers the step." : "A good start; add the missing ideas below.", key_ideas_found: found, key_ideas_missing: missing, uncertain: false });
  }
  if (path.match(/^\/api\/units\/[^/]+\/(studied|regenerate)$/)) return json({ ok: true });
  if ((m = path.match(/^\/api\/exercises\/([^/]+)\/check$/))) {
    exAttempts++;
    const code = String(body.code);
    const t1 = /max|index|argmax/.test(code), t2 = /random\(\)|rng\.random|randrange|randint|choice/.test(code), t3 = /return/.test(code) && !/^\s*pass\s*$/m.test(code);
    const tests = [{ name: "exploits when eps = 0", ok: t1 && t3, output: t1 && t3 ? "" : "expected 2, got None" }, { name: "explores sometimes when eps = 1", ok: t2 && t3, output: t2 && t3 ? "" : "never chose a random action in 200 tries" }, { name: "returns a valid index", ok: t3, output: t3 ? "" : "returned None" }];
    const n = tests.filter((t) => t.ok).length;
    return json({ attempt: exAttempts, passed: n === 3, ran: true, tests, level: n === 3 ? "correct" : n ? "partial" : "incorrect", feedback: n === 3 ? "Well done: both branches work." : "Your function does not return an action in every case yet.", misconception: n < 3 && !t2 ? "forgetting the exploration branch" : "", solution_available: exAttempts >= 2 });
  }
  if (path.match(/^\/api\/exercises\/[^/]+\/hint$/)) return json({ hint: "Draw a number with `rng.random()`. If it is below `eps`, return `rng.randrange(len(Q_row))`." });
  if (path.match(/^\/api\/exercises\/[^/]+\/solution$/)) return json({ solution: "def choose_action(Q_row, eps, rng):\n    if rng.random() < eps:\n        return rng.randrange(len(Q_row))\n    return max(range(len(Q_row)), key=lambda a: Q_row[a])\n", explanation: "The first branch explores; the second returns the index of the largest value." });
  return json({ detail: `No fake route for ${path}` }, 404);
};

// ---------------------------------------------------------------- page
const unit = previewUnit();
function Preview() {
  const [ask, setAsk] = useState<AskContext | null>(null);
  const [changes, setChanges] = useState(0);
  return (
    <>
      <UnitPage moduleId="m-demo" unit={unit} onAsk={setAsk} onChanged={() => setChanges((n) => n + 1)} onOpenConcept={(id) => setAsk({ title: `Concept ${id}`, text: "(the shell would open the concept map here)" })} />
      <p className="small mute" style={{ padding: "0 var(--gut) 40px" }} data-testid="changes">Preview: {changes} change events sent to the shell.</p>
      {ask ? (
        <div className="panel noread" role="dialog" aria-label="Ask (preview)" style={{ position: "fixed", right: 12, bottom: 12, width: "min(420px, 92vw)", maxHeight: "50vh", overflow: "auto", zIndex: 50, boxShadow: "0 12px 30px var(--shadow)" }}>
          <b>Ask the tutor (preview)</b>
          <p className="small mute" style={{ margin: "4px 0" }}>{ask.title}{ask.conceptId ? ` · concept ${ask.conceptId}` : ""}</p>
          <pre className="plain" style={{ whiteSpace: "pre-wrap", maxHeight: 200, overflow: "auto" }}>{ask.text}</pre>
          <button type="button" onClick={() => setAsk(null)}>Close</button>
        </div>
      ) : null}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<StrictMode><Preview /></StrictMode>);
