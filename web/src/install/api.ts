// Client for the install API (backend api/install.py): the catalogue with status, start, job progress and cancel.
import { req } from "../lib/api";

export type InstallKind = "tool" | "voice" | "model" | "runtime";
export type JobState = "queued" | "running" | "done" | "failed" | "cancelled";
export type ItemState =
  | "pending" | "running" | "installed" | "skipped" | "needsAdmin" | "manual" | "failed" | "blocked" | "cancelled";

export interface InstallPlan {
  available: boolean;
  method: string;
  // true when the step needs administrator rights, then `command` is what the learner copies
  admin: boolean;
  command: string;
  note: string;
  sizeMb: number;
}

export interface InstallEntry {
  id: string;
  kind: InstallKind;
  group: string;
  name: string;
  summary: string;
  sizeMb: number;
  licence: string;
  source: string;
  needs: string[];
  tier?: string;
  installed: boolean;
  version: string;
  plan: InstallPlan;
  // the job that installs it now, or null
  job: string | null;
}

export interface InstallItem {
  id: string;
  name: string;
  state: ItemState;
  percent: number;
  message: string;
  command: string;
  admin: boolean;
  sizeMb: number;
}

export interface InstallJob {
  id: string;
  ids: string[];
  state: JobState;
  percent: number;
  items: InstallItem[];
  log: string[];
  error: string;
  attention: string[];
}

export interface InstallCatalogue {
  env: { os: "macos" | "linux" | "windows"; arch: string; managers: string[]; memoryGb: number; isRoot: boolean };
  components: InstallEntry[];
  starter: { ids: string[]; preload: string };
}

export const installApi = {
  list: () => req<InstallCatalogue>("GET", "/install"),
  one: (id: string) => req<InstallEntry>("GET", `/install/components/${id}`),
  start: (ids: string[]) => req<InstallJob>("POST", "/install/start", { ids }),
  job: (id: string) => req<InstallJob>("GET", `/install/jobs/${id}`),
  cancel: (id: string) => req<InstallJob>("POST", `/install/jobs/${id}/cancel`),
};

export function jobEnded(job: InstallJob): boolean {
  return job.state === "done" || job.state === "failed" || job.state === "cancelled";
}

// The size of a component as text
export function sizeText(mb: number): string {
  if (mb <= 0) return "";
  return mb >= 1000 ? `${(mb / 1000).toFixed(1)} GB` : `${mb} MB`;
}

export interface HardwareInfo {
  gpu: "metal" | "cuda" | "rocm" | "vulkan" | "none";
  gpuName: string;
  vramGb: number;
  cpuCores: number;
  ramGb: number;
  ollama: { name: string; gpuPercent: number }[];
}

export const hardwareApi = { get: () => req<HardwareInfo>("GET", "/mathbuzz/hardware") };
