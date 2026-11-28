// The "Ask about this" chip near a selection (text, or a visual block) and its keyboard shortcut (Alt+Shift+A).
// It is rendered by the unit page next to useSelectionAsk(); the chip never steals the text selection.
import { useEffect } from "react";
import { askContextFromAnchor, type SelectionAnchor, type SelectionState } from "../unit/selection";
import "./selection.css";

export type SelectionAskContext = ReturnType<typeof askContextFromAnchor>;

export function SelectionChip({ selection, onAsk, onClear, holdFocus }: {
  selection: SelectionState | null; onAsk: (ctx: SelectionAskContext) => void; onClear: () => void; holdFocus?: (on: boolean) => void;
}) {
  const anchor: SelectionAnchor | null = selection?.anchor ?? null;
  const go = () => { if (!anchor) return; onAsk(askContextFromAnchor(anchor)); onClear(); getSelection()?.removeAllRanges(); };
  useEffect(() => {
    if (!anchor) return;
    const key = (e: KeyboardEvent) => { if (e.altKey && e.shiftKey && e.code === "KeyA") { e.preventDefault(); go(); } };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }); // eslint-disable-line react-hooks/exhaustive-deps
  if (!selection || !anchor) return null;
  const what = anchor.kind === "text" ? "the selected text" : `this ${anchor.kind === "chart" ? "chart" : anchor.kind}`;
  return (
    <button type="button" className="sel-chip noread" data-sel-chip style={{ top: selection.place.top, left: selection.place.left }}
      aria-label={`Ask the tutor about ${what}`}
      onMouseDown={(e) => e.preventDefault()} onFocus={() => holdFocus?.(true)} onBlur={() => holdFocus?.(false)} onClick={go}>
      Ask about this <kbd aria-hidden="true">Alt+Shift+A</kbd>
    </button>
  );
}
