// What an install button shows, and the polling that follows a job. Pure functions so tests can drive them.
import { jobEnded, type InstallEntry, type InstallItem, type InstallJob } from "./api";

export type ButtonKind = "loading" | "install" | "running" | "installed" | "admin" | "manual" | "error";

export interface ButtonView {
  kind: ButtonKind;
  label: string;
  percent: number | null;
  message: string;
  // the command to copy when an administrator is needed
  command: string;
}

export function itemFor(job: InstallJob | null, id: string): InstallItem | null {
  if (!job) return null;
  return job.items.find((i) => i.id === id) ?? null;
}

export function buttonView(entry: InstallEntry | null, job: InstallJob | null, error: string): ButtonView {
  const none = { percent: null, message: "", command: "" };
  if (error) return { ...none, kind: "error", label: "Retry", message: error };
  if (!entry) return { ...none, kind: "loading", label: "Checking" };
  const item = itemFor(job, entry.id);
  const active = job && (job.state === "queued" || job.state === "running");
  //inside a bigger job (the starter set) an item that is already finished shows as installed, not as the whole job
  const itemDone = !!item && (item.percent >= 100 || (item.state as string) === "done");
  if (entry.installed && (!active || itemDone)) return { ...none, kind: "installed", label: "Installed" };
  if (active) {
    const waiting = !item || item.state === "pending";
    return {
      kind: "running", label: waiting ? "Waiting" : "Installing", percent: item ? Math.round(item.percent) : null,
      message: item?.message ?? "", command: "",
    };
  }
  if (item && (item.state === "needsAdmin" || item.admin)) {
    return { kind: "admin", label: "Check again", percent: null, message: item.message, command: item.command };
  }
  if (item && item.state === "manual") {
    return { kind: "manual", label: "Check again", percent: null, message: item.message, command: "" };
  }
  if (item && (item.state === "failed" || item.state === "blocked")) {
    return { kind: "error", label: "Retry", percent: null, message: item.message || job?.error || "", command: "" };
  }
  if (!entry.plan.available) {
    return { kind: "manual", label: "Check again", percent: null, message: entry.plan.note, command: "" };
  }
  if (entry.plan.admin) {
    return { kind: "admin", label: "Check again", percent: null, message: entry.plan.note, command: entry.plan.command };
  }
  return { ...none, kind: "install", label: "Install" };
}

export interface FollowDeps {
  fetchJob: (id: string) => Promise<InstallJob>;
  sleep: (ms: number) => Promise<void>;
  onUpdate: (job: InstallJob) => void;
  cancelled: () => boolean;
}

// Poll a job until it ends, stops when cancelled or after repeated network errors (returns null then)
export async function followJob(start: InstallJob, deps: FollowDeps, delayMs = 800): Promise<InstallJob | null> {
  let job = start;
  let failures = 0;
  deps.onUpdate(job);
  while (!jobEnded(job)) {
    await deps.sleep(delayMs);
    if (deps.cancelled()) return null;
    try {
      job = await deps.fetchJob(job.id);
      failures = 0;
      deps.onUpdate(job);
    } catch {
      failures += 1;
      if (failures >= 5) return null;
    }
  }
  return job;
}
