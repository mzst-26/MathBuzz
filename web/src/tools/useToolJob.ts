// useToolJob: follows a queued tool job until it is done or failed. pollJob holds the logic so tests can drive it.
import { useEffect, useState } from "react";
import { toolsApi, type ToolJob } from "./api";

export interface PollDeps {
  fetchJob: (id: string) => Promise<ToolJob>;
  sleep: (ms: number) => Promise<void>;
  onUpdate: (job: ToolJob) => void;
  cancelled: () => boolean;
}

const FIRST_DELAY_MS = 400;
const MAX_DELAY_MS = 3000;
const MAX_FAILURES = 5;

function finished(job: ToolJob): boolean {
  return job.status === "done" || job.status === "failed";
}

// Poll a job with a growing delay; stops when it ends, when cancelled, or after repeated network errors
export async function pollJob(start: ToolJob, deps: PollDeps): Promise<ToolJob | null> {
  let job = start;
  let delay = FIRST_DELAY_MS;
  let failures = 0;
  deps.onUpdate(job);
  while (!finished(job)) {
    await deps.sleep(delay);
    if (deps.cancelled()) {
      return null;
    }
    try {
      job = await deps.fetchJob(job.id);
      failures = 0;
      deps.onUpdate(job);
    } catch {
      failures += 1;
      if (failures >= MAX_FAILURES) {
        return null;
      }
    }
    delay = Math.min(MAX_DELAY_MS, Math.round(delay * 1.5));
  }
  return job;
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export interface ToolJobState {
  job: ToolJob | null;
  done: boolean;
  error: string | null;
}

// Follow a job the caller started (from toolsApi.run); pass null to follow nothing
export function useToolJob(start: ToolJob | null): ToolJobState {
  const [job, setJob] = useState<ToolJob | null>(start);
  const [lost, setLost] = useState(false);

  useEffect(() => {
    if (!start) {
      setJob(null);
      return;
    }
    let stopped = false;
    setLost(false);
    const deps: PollDeps = {
      fetchJob: toolsApi.job,
      sleep: wait,
      onUpdate: (next) => {
        if (!stopped) {
          setJob(next);
        }
      },
      cancelled: () => stopped,
    };
    pollJob(start, deps).then((last) => {
      if (!stopped && last === null) {
        setLost(true);
      }
    });
    return () => {
      stopped = true;
    };
  }, [start]);

  let error: string | null = null;
  if (lost) {
    error = "Lost contact with the tool job. Try again.";
  } else if (job?.status === "failed") {
    error = job.error ?? "The tool failed.";
  }
  return { job, done: job?.status === "done", error };
}
