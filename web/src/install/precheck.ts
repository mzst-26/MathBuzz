// Before a download: the internet speed and the battery, then an estimate of time and battery use with advice.
import { req } from "../lib/api";

export interface Battery { percent: number; charging: boolean }
export interface Check { mbps: number | null; battery: Battery | null }
export interface Estimate { minutes: number | null; drain: number | null; level: "ok" | "warn" | "stop"; tips: string[] }

const DRAIN_PER_MIN = 0.25;   // % of battery a laptop uses per minute while downloading and writing to disk (rough)
let cached: { at: number; check: Check } | null = null;

/** Speed from the local server (it downloads for 4 s), battery from the server or else the browser; kept 10 minutes. */
export async function runCheck(): Promise<Check> {
  if (cached && Date.now() - cached.at < 600_000) return cached.check;
  let check: Check = { mbps: null, battery: null };
  try { check = await req<Check>("GET", "/install/precheck"); } catch { /* offline or old server */ }
  if (!check.battery) {
    try {
      const b = await (navigator as Navigator & { getBattery?: () => Promise<{ level: number; charging: boolean }> }).getBattery?.();
      if (b) check = { ...check, battery: { percent: Math.round(b.level * 100), charging: b.charging } };
    } catch { /* no battery api */ }
  }
  cached = { at: Date.now(), check };
  return check;
}

export function estimate(sizeMb: number, c: Check): Estimate {
  const tips: string[] = [];
  const minutes = c.mbps ? Math.max(1, Math.round((sizeMb * 8) / c.mbps / 60)) : null;
  const onBattery = !!c.battery && !c.battery.charging;
  const drain = onBattery && minutes !== null ? Math.min(100, Math.round(minutes * DRAIN_PER_MIN)) : null;
  let level: Estimate["level"] = "ok";
  if (c.mbps === null) { tips.push("Could not measure the internet speed. It may be offline or slow."); level = "warn"; }
  else if (c.mbps < 5) { tips.push("Your connection is slow. A wired or faster network will help."); level = "warn"; }
  if (onBattery && c.battery) {
    const left = c.battery.percent - (drain ?? 0);
    if (left < 15) { tips.push("Plug in first: the battery may run out before it finishes."); level = "stop"; }
    else if (c.battery.percent < 40 || (drain ?? 0) > 10) { tips.push("Plug in to be safe."); if (level === "ok") level = "warn"; }
  }
  if (minutes !== null && minutes > 30) tips.push("Long download: keep the app open. You can keep studying meanwhile.");
  if (!tips.length) tips.push("Good to go.");
  return { minutes, drain, level, tips };
}

export const timeText = (m: number | null) => (m === null ? "unknown time" : m < 60 ? `about ${m} min` : `about ${Math.round(m / 6) / 10} h`);
