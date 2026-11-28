// Excalidraw renderer: a whiteboard the student edits, started from our layout (excalidrawScene.ts). The package is
// heavy, so it is only imported here, and its fonts come from /vendor/excalidraw/ (never a CDN).
import { useEffect, useState, type ComponentType } from "react";
import { boardSkeleton } from "./excalidrawScene";
import type { RendererProps } from "./types";

interface Loaded {
  Excalidraw: ComponentType<Record<string, unknown>>;
  elements: unknown[];
}

declare global {
  interface Window {
    EXCALIDRAW_ASSET_PATH?: string | string[];
  }
}

async function loadBoard(spec: Record<string, unknown>): Promise<Loaded> {
  window.EXCALIDRAW_ASSET_PATH = "/vendor/excalidraw/";
  const [lib] = await Promise.all([import("@excalidraw/excalidraw"), import("@excalidraw/excalidraw/index.css")]);
  const convert = lib.convertToExcalidrawElements as unknown as (s: unknown[], o?: Record<string, unknown>) => unknown[];
  return { Excalidraw: lib.Excalidraw as unknown as ComponentType<Record<string, unknown>>, elements: convert(boardSkeleton(spec), { regenerateIds: false }) };
}

export default function ExcalidrawView({ spec }: RendererProps) {
  const [board, setBoard] = useState<Loaded | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) {
      return;
    }
    let live = true;
    loadBoard(spec)
      .then((b) => live && setBoard(b))
      .catch(() => live && setError("The sketch board could not be opened."));
    return () => {
      live = false;
    };
  }, [spec, open]);

  if (!open) {
    return (
      <div className="la-br-board-closed">
        <p>{String(spec.prompt ?? "") || "A sketch board to draw on."}</p>
        <button type="button" className="la-br-btn" onClick={() => setOpen(true)}>Open sketch board</button>
      </div>
    );
  }
  if (error) {
    return <p className="la-br-error" role="alert">{error}</p>;
  }
  if (!board) {
    return <p className="la-br-wait mute">Opening the sketch board…</p>;
  }
  const { Excalidraw } = board;
  return (
    <div className="la-br-board">
      <Excalidraw
        initialData={{ elements: board.elements, appState: { viewBackgroundColor: "#ffffff", currentItemFontFamily: 5 }, scrollToContent: true }}
        UIOptions={{ canvasActions: { loadScene: false, saveToActiveFile: false, export: { saveFileToDisk: true } } }}
        excalidrawAPI={(api: { scrollToContent(target?: unknown, opts?: Record<string, unknown>): void }) => {
          window.setTimeout(() => api.scrollToContent(undefined, { fitToViewport: true, viewportZoomFactor: 0.7, maxZoom: 1.1 }), 60);
        }}
      />
    </div>
  );
}
