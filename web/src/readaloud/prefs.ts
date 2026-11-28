// Read Aloud settings that are not voice settings: highlight the block being read. (Voice, speed and "scroll to
// follow" live in lib/voice.ts prefs.) Stored in localStorage under la-readaloud; highlight defaults to on.
const KEY = "la-readaloud";

export function readHighlight(): boolean {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return !(v && v.highlight === false);
  } catch {
    return true;
  }
}

export function writeHighlight(on: boolean): void {
  try { localStorage.setItem(KEY, JSON.stringify({ highlight: on })); } catch { /* storage unavailable */ }
  window.dispatchEvent(new Event("la:readaloud-prefs"));
}

// Opening the Read Aloud settings section: the host (ReadAloudSettingsHost) listens for this event
export const OPEN_EVENT = "la:open-readaloud-settings";
export function openReadAloudSettings(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(OPEN_EVENT));
}
