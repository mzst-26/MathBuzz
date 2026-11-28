// Asking about any part of the material: a text selection inside a step, or a click (or Enter) on a visual block.
// The hook only finds the anchor and a place for the "Ask about this" chip; the tutor (tutor/SelectionAsk.tsx and
// ChatView) does the rest. Blocks are found through the wrapper the unit page puts round each block:
// <div class="blk" data-block="2" data-kind="visual"> (see docs/tasks/S4.md, For the coordinator).
import { useCallback, useEffect, useRef, useState, type RefObject } from "react";

export type SelectionKind = "text" | "visual" | "code" | "chart" | "table";
export interface SelectionAnchor {
  unitId: string; sectionId: string; stepId: string; blockIndex: number; kind: SelectionKind; text: string; specSummary: string;
}
/** An AskContext of the unit page that carries the anchor of a selection (UnitPage.tsx AskContext gets the same field). */
export interface AskWithSelection { stepId?: string; title: string; text: string; conceptId?: string | null; selection?: SelectionAnchor }
export interface ChipPlace { top: number; left: number }
export interface SelectionState { anchor: SelectionAnchor; place: ChipPlace }

export const MAX_TEXT = 1500;
const BLOCK_KINDS: SelectionKind[] = ["text", "visual", "code", "chart", "table"];
/** Blocks that are selected as a whole by a click or Enter, because their text cannot be selected sensibly. */
const WHOLE: SelectionKind[] = ["visual", "chart"];
const INTERACTIVE = "button, input, select, textarea, a, summary, [contenteditable]";
const OUTSIDE = ".noread, .tt, [data-sel-chip], textarea, input";

const elementOf = (n: Node | null): Element | null => (n instanceof Element ? n : n?.parentElement ?? null);
const squash = (s: string) => s.replace(/\s+/g, " ").trim();

/** The kind of a block: the wrapper's data-kind, else guessed from what is inside. */
export function kindOfBlock(block: Element | null): SelectionKind {
  const given = block?.getAttribute("data-kind") as SelectionKind | null;
  if (given && BLOCK_KINDS.includes(given)) return given;
  if (!block) return "text";
  if (block.matches(".code") || block.querySelector(".code")) return "code";
  if (block.matches("table, .tbl") || block.querySelector("table, .tbl")) return "table";
  if (block.matches("canvas") || block.querySelector("canvas")) return "chart";
  if (block.matches("figure, svg, .visual, .vis") || block.querySelector("figure, svg, .visual, .vis")) return "visual";
  return "text";
}

/** A short plain description of a visual: its label, title or caption. */
export function summaryOf(block: Element): string {
  const own = block.getAttribute("aria-label");
  if (own) return squash(own).slice(0, 300);
  const labelled = block.querySelector("[aria-label], figcaption, title, h4, caption");
  const text = labelled?.getAttribute("aria-label") || labelled?.textContent || "";
  return squash(text || block.textContent || "A figure").slice(0, 300);
}

/** The anchor of a node of the page (and the text chosen there), or null when it is outside every section of the root. */
export function anchorOf(root: Element, unitId: string, node: Node | null, text: string, whole = false): SelectionAnchor | null {
  const el = elementOf(node);
  if (!el || !root.contains(el) || el.closest(OUTSIDE)) return null;
  // text outside a step (a section heading or lead) asks about that section, through its first step
  const step = el.closest<HTMLElement>(".step") ?? (whole ? null : el.closest("section")?.querySelector<HTMLElement>(".step") ?? null);
  if (!step) return null;
  const block = el.closest<HTMLElement>("[data-block]");
  const kind = whole ? kindOfBlock(block) : (() => { const k = kindOfBlock(block); return k === "code" || k === "table" ? k : "text"; })();
  const index = block ? Number(block.dataset.block) : -1;
  const body = whole && block ? squash(block.textContent || "") : text;
  return {
    unitId, sectionId: step.closest("section")?.id ?? "", stepId: step.id.replace(/^step-/, ""),
    blockIndex: Number.isInteger(index) ? index : -1, kind,
    text: body.slice(0, MAX_TEXT), specSummary: whole && block ? summaryOf(block) : "",
  };
}

/** A visual or chart block is selected by a click on it, or by Enter or Space when it has the focus. */
export function wholeBlockAt(root: Element, target: EventTarget | null, key = false): HTMLElement | null {
  const el = elementOf(target as Node | null);
  const block = el?.closest<HTMLElement>("[data-block]") ?? null;
  if (!el || !block || !root.contains(block) || !WHOLE.includes(kindOfBlock(block))) return null;
  if (key) return target === block ? block : null;
  return el.closest(INTERACTIVE) ? null : block;
}

const placeFor = (r: { top: number; bottom: number; left: number }): ChipPlace => {
  const w = typeof innerWidth === "number" ? innerWidth : 1024;
  return { top: Math.max(8, r.bottom + 8), left: Math.max(8, Math.min(r.left, w - 190)) };
};

/** The hook: watch the page inside `root`, offer an anchor and a place for the chip. `clear` hides the chip. */
export function useSelectionAsk(root: RefObject<HTMLElement | null>, unitId: string) {
  const [state, setState] = useState<SelectionState | null>(null);
  const chipFocus = useRef(false);
  const timer = useRef(0);
  const clear = useCallback(() => setState(null), []);

  useEffect(() => {
    const show = (anchor: SelectionAnchor | null, rect: { top: number; bottom: number; left: number } | null) => {
      if (anchor && rect) setState({ anchor, place: placeFor(rect) });
    };
    const read = () => {
      const el = root.current, sel = getSelection();
      if (!el || !sel) return;
      if (!sel.rangeCount || sel.isCollapsed) { if (!chipFocus.current) setState((s) => (s && WHOLE.includes(s.anchor.kind) ? s : null)); return; }
      const range = sel.getRangeAt(0);
      const text = squash(sel.toString());
      if (text.length < 2) return;
      const anchor = anchorOf(el, unitId, range.commonAncestorContainer, text);
      const r = range.getBoundingClientRect?.();
      show(anchor, r && (r.width || r.height) ? r : { top: 120, bottom: 120, left: 16 });
    };
    const onChange = () => { clearTimeout(timer.current); timer.current = window.setTimeout(read, 180); };
    const choose = (block: HTMLElement) => {
      const anchor = anchorOf(root.current!, unitId, block, "", true);
      show(anchor, block.getBoundingClientRect());
    };
    const onClick = (e: MouseEvent) => {
      if (!root.current) return;
      const block = wholeBlockAt(root.current, e.target);
      if (block) choose(block);
    };
    const onKey = (e: KeyboardEvent) => {
      if (!root.current) return;
      if (e.key === "Escape") { setState(null); return; }
      if (e.key !== "Enter" && e.key !== " ") return;
      const block = wholeBlockAt(root.current, e.target, true);
      if (block) { e.preventDefault(); choose(block); }
    };
    document.addEventListener("selectionchange", onChange);
    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey);
    return () => { clearTimeout(timer.current); document.removeEventListener("selectionchange", onChange); document.removeEventListener("click", onClick); document.removeEventListener("keydown", onKey); };
  }, [root, unitId]);

  /** The chip tells the hook it has the focus, so that losing the text selection does not hide it. */
  const holdFocus = useCallback((on: boolean) => { chipFocus.current = on; }, []);
  return { selection: state, clear, holdFocus };
}

/** What the tutor needs to open on a selection (an AskContext with the anchor). The step title is read from the page. */
export function askContextFromAnchor(a: SelectionAnchor) {
  const h = typeof document === "undefined" ? null : document.getElementById(`step-${a.stepId}`)?.querySelector("h3");
  const title = squash(h?.textContent ?? "") || "the selected part";
  return { stepId: a.stepId, title, text: a.text || a.specSummary, conceptId: null as string | null, selection: a };
}
