// In-app voice installation: POST /api/voices/install starts the pinned, checksum-verified installer in the background
// (one at a time, the same as ./start --get-voice <engine>), GET /api/voices/install reports its progress.
import { req } from "./api";

export type InstallState = "idle" | "running" | "done" | "failed";
export interface InstallChoice { id: string; label: string; size: string; licence: string; quality: string; installed: boolean; command: string }
export interface InstallStatus {
  state: InstallState;
  running: boolean;
  engine: string | null;
  percent: number | null;
  exitCode: number | null;
  log: string[];
  choices: InstallChoice[];
}

const STATES: InstallState[] = ["idle", "running", "done", "failed"];
const ENGINE_RE = /^[a-z]{2,20}$/;

function text(x: unknown, n: number): string {
  return typeof x === "string" ? x.slice(0, n) : "";
}

function parseChoices(raw: unknown): InstallChoice[] {
  const out: InstallChoice[] = [];
  if (!Array.isArray(raw)) return out;
  for (const c of raw) {
    if (!c || typeof c !== "object") continue;
    const o = c as Record<string, unknown>;
    const id = text(o.id, 20);
    if (!ENGINE_RE.test(id)) continue;
    out.push({
      id, label: text(o.label, 40) || id, size: text(o.size, 80), licence: text(o.licence, 160), quality: text(o.quality, 160),
      installed: o.installed === true, command: text(o.command, 80),
    });
  }
  return out;
}

// Keep only well-formed fields of the server's answer
export function parseInstallStatus(raw: unknown): InstallStatus {
  const o = raw && typeof raw === "object" ? raw as Record<string, unknown> : {};
  const state = STATES.includes(o.state as InstallState) ? o.state as InstallState : "idle";
  const percent = typeof o.percent === "number" && Number.isFinite(o.percent) ? Math.max(0, Math.min(100, o.percent)) : null;
  const engine = typeof o.engine === "string" && ENGINE_RE.test(o.engine) ? o.engine : null;
  const log = Array.isArray(o.log) ? o.log.filter((x): x is string => typeof x === "string").slice(-40).map((x) => x.slice(0, 300)) : [];
  const exitCode = typeof o.exit_code === "number" ? o.exit_code : null;
  return { state, running: state === "running", engine, percent, exitCode, log, choices: parseChoices(o.choices) };
}

export async function installStatus(): Promise<InstallStatus> {
  return parseInstallStatus(await req<unknown>("GET", "/voices/install"));
}

// Start installing one engine. Rejects with the server's reason (for example another install is running).
export async function startInstall(engine: string): Promise<InstallStatus> {
  return parseInstallStatus(await req<unknown>("POST", "/voices/install", { engine }));
}
