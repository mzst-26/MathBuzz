// Tool buttons of the tutor: Draw a diagram, Run this, Show in 3D, Make flashcards. Each asks the server to pick a
// tool for the current step (POST /api/tools/suggest, the module assistant's preferred tools first), runs the planned
// call (POST /api/tools/run) and shows what the tool made with ArtifactView. The server sends the chosen tool's guide
// and templates to the model, so the model only fills a vetted template.
import { lazy, Suspense, useState } from "react";
import { toolsApi, type Suggestion, type ToolJob } from "../tools/api";
import { useToolJob } from "../tools/useToolJob";

// the artefact view loads in its own chunk, only when a tool made something
const ArtifactView = lazy(() => import("../tools/ArtifactView").then((m) => ({ default: m.ArtifactView })));

export interface ToolAction { id: string; label: string; output: string; verb: string }

export const TOOL_ACTIONS: ToolAction[] = [
  { id: "draw", label: "Draw a diagram", output: "diagram", verb: "Draw a diagram of" },
  { id: "run", label: "Run this", output: "run", verb: "Run and show the result of" },
  { id: "3d", label: "Show in 3D", output: "3d", verb: "Show in 3D" },
  { id: "cards", label: "Make flashcards", output: "", verb: "Make Anki flashcards for" },
];

/** The request a tool button sends: the action verb and what the student is looking at. */
export function toolRequest(action: ToolAction, focus: string): string {
  return `${action.verb}: ${focus || "this module"}`.slice(0, 1900);
}

/** Pick a tool for an action and start its run; a message when no tool fits or the plan failed. */
export async function startToolAction(
  action: ToolAction, focus: string, moduleId: string,
  api: Pick<typeof toolsApi, "suggest" | "run"> = toolsApi,
): Promise<{ job: ToolJob | null; params: Record<string, unknown>; message: string }> {
  const s: Suggestion = await api.suggest(toolRequest(action, focus), moduleId, action.output);
  const plan = s.plan;
  if (!plan || plan.error || !s.pick.tool) {
    return { job: null, params: {}, message: plan?.error ?? "No installed tool fits this. See the Tools panel." };
  }
  const params = plan.params ?? {};
  // a refused run (not installed, bad params, no sandbox) comes back as an error the caller shows
  const job = await api.run({ tool: plan.tool, action: plan.action, template: plan.template ?? null, params, moduleId });
  return { job, params, message: "" };
}

export function ToolActions({ moduleId, focus, disabled }: { moduleId: string; focus: string; disabled?: boolean }) {
  const [start, setStart] = useState<ToolJob | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { job, done, error } = useToolJob(start);

  const go = async (action: ToolAction) => {
    setBusy(true);
    setMessage("Choosing a tool…");
    setStart(null);
    try {
      const out = await startToolAction(action, focus, moduleId);
      setMessage(out.message);
      setStart(out.job);
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "The tool request failed.");
    } finally {
      setBusy(false);
    }
  };

  const running = job && !done && !error;
  return (
    <div className="tt-tools">
      <div className="tt-toolrow" role="group" aria-label="Tools">
        {TOOL_ACTIONS.map((a) => (
          <button key={a.id} type="button" disabled={disabled || busy || !!running} onClick={() => void go(a)}>{a.label}</button>
        ))}
      </div>
      {message || running || error ? (
        <p className="small mute tt-toolmsg" role="status">
          {error ?? (running ? `${job?.tool ?? "Tool"} is working…` : message)}
        </p>
      ) : null}
      {done && job?.artifact ? (
        <Suspense fallback={<p className="small mute tt-toolmsg">Loading the result…</p>}>
          <ArtifactView artifact={job.artifact} tool={job.tool} template={job.template} />
        </Suspense>
      ) : null}
    </div>
  );
}
