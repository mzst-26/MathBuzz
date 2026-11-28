// Client for the tools API (backend api/tools.py): the catalogue, runs, jobs, suggestions and artefact files.
import { req } from "../lib/api";

export type ToolCost = "fast" | "medium" | "slow";

export interface ToolAction {
  id: string;
  summary: string;
  templates: string[];
}

export interface ToolTemplate {
  id: string;
  title: string;
  summary: string;
}

export interface ToolInfo {
  id: string;
  name: string;
  licence: string;
  homepage: string;
  summary: string;
  adds: string;
  installed: boolean;
  version: string;
  missing: string[];
  install: { mac: string; linux: string; notes: string };
  cost: ToolCost;
  sandbox: "required" | "preferred" | "none";
  // "browser" tools draw a stored spec in the page and need no install
  runsIn?: "server" | "browser";
  subjects: string[];
  outputs: string[];
  actions: ToolAction[];
  templates: ToolTemplate[];
}

export interface ToolCatalogue {
  tools: ToolInfo[];
  problems: string[];
  sandbox: { mode: string; detail: string; toolHook: boolean };
}

export interface ArtifactFile {
  name: string;
  mime: string;
  size: number;
}

export interface Artifact {
  hash: string;
  files: ArtifactFile[];
  result: Record<string, unknown> | null;
  log: string;
}

export type JobStatus = "queued" | "running" | "done" | "failed";

export interface ToolJob {
  id: string;
  tool: string;
  action: string;
  template: string;
  quality: "preview" | "final";
  cost: ToolCost;
  status: JobStatus;
  progress: number;
  message: string;
  error: string | null;
  cached: boolean;
  artifact: Artifact | null;
}

export interface RunRequest {
  tool: string;
  action: string;
  template?: string | null;
  params: Record<string, unknown>;
  moduleId?: string;
  quality?: "preview" | "final";
  wait?: boolean;
}

export interface ToolPlan {
  tool: string;
  action: string;
  template?: string;
  params?: Record<string, unknown>;
  by?: string;
  error?: string;
}

export interface Suggestion {
  pick: { tool: string | null; action: string | null; by: string };
  plan: ToolPlan | null;
}

// The visual block a page stores once a tool has rendered it (PLAN_V3 section 4)
export interface ArtifactBlock {
  kind: "artifact";
  tool: string;
  action: string;
  template: string;
  params: Record<string, unknown>;
  artifact: { hash: string; files: string[] };
}

export const toolsApi = {
  list: (refresh = false) => req<ToolCatalogue>("GET", refresh ? "/tools?refresh=true" : "/tools"),
  run: (body: RunRequest) => req<ToolJob>("POST", "/tools/run", body),
  job: (id: string) => req<ToolJob>("GET", `/tools/jobs/${encodeURIComponent(id)}`),
  suggest: (request: string, moduleId = "", output = "") =>
    req<Suggestion>("POST", "/tools/suggest", { request, moduleId, output }),
};

const HASH = /^[0-9a-f]{64}$/;
const NAME = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;

// The URL of one artefact file, or "" when the hash or name is not a valid one
export function artifactUrl(hash: string, file: string): string {
  if (!HASH.test(hash) || !NAME.test(file)) {
    return "";
  }
  return `/api/artifacts/${hash}/${encodeURIComponent(file)}`;
}

export type ViewKind = "model" | "video" | "image" | "none";

// The kind of view a file needs, from its name
export function viewKind(file: string): ViewKind {
  const lower = file.toLowerCase();
  if (lower.endsWith(".glb")) {
    return "model";
  }
  if (lower.endsWith(".mp4") || lower.endsWith(".webm")) {
    return "video";
  }
  if (lower.endsWith(".png") || lower.endsWith(".svg") || lower.endsWith(".jpg") || lower.endsWith(".gif")) {
    return "image";
  }
  return "none";
}

const ORDER: ViewKind[] = ["model", "video", "image"];

// The file to show first: a 3D model, then a video, then an image (SVG before PNG)
export function primaryFile(files: string[]): string | null {
  for (const kind of ORDER) {
    const found = files.filter((f) => viewKind(f) === kind);
    if (found.length > 0) {
      const svg = found.find((f) => f.toLowerCase().endsWith(".svg"));
      return svg ?? found[0];
    }
  }
  return null;
}

// The still image shown next to a model as its poster, if there is one
export function posterFile(files: string[]): string | null {
  return files.find((f) => viewKind(f) === "image") ?? null;
}

// An artefact block from a finished job and the params it ran with
export function blockFromJob(job: ToolJob, params: Record<string, unknown>): ArtifactBlock | null {
  if (job.status !== "done" || !job.artifact) {
    return null;
  }
  return {
    kind: "artifact",
    tool: job.tool,
    action: job.action,
    template: job.template,
    params,
    artifact: { hash: job.artifact.hash, files: job.artifact.files.map((f) => f.name) },
  };
}
