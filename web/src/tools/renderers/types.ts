// Shared types and helpers for browser tool renderers: the spec document the backend stores and safe text.

// The artefact a browser tool run stores as spec.json (backend tools/browser.py)
export interface BrowserDoc {
  renderer: string;
  template: string;
  templateVersion: number;
  toolVersion: string;
  spec: Record<string, unknown>;
}

export interface RendererProps {
  spec: Record<string, unknown>;
  template: string;
}

// Characters that could break out of a diagram language or markup; the backend schemas already refuse them
const UNSAFE = /[\\"<>{}#$`|;\u0000-\u001f]/g;

// Plain text safe to place inside a quoted diagram label, cut to a length
export function safeLabel(value: unknown, max = 120): string {
  const text = typeof value === "string" ? value : typeof value === "number" ? String(value) : "";
  return text.replace(UNSAFE, " ").slice(0, max).trim();
}

// A list from a spec field, or an empty list
export function listOf<T = Record<string, unknown>>(value: unknown): T[] {
  return Array.isArray(value) ? (value as T[]) : [];
}

// A string from a spec field, or a fallback
export function textOf(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

// A finite number from a spec field, or a fallback
export function numberOf(value: unknown, fallback = 0): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

// True when a spec doc has the shape a renderer can use
export function isBrowserDoc(value: unknown): value is BrowserDoc {
  if (!value || typeof value !== "object") {
    return false;
  }
  const doc = value as Record<string, unknown>;
  return typeof doc.renderer === "string" && typeof doc.template === "string" && !!doc.spec && typeof doc.spec === "object";
}
