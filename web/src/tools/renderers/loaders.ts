// The browser tool renderers, each loaded on demand so the main bundle does not grow.
import type { ComponentType } from "react";
import type { RendererProps } from "./types";

type Loader = () => Promise<{ default: ComponentType<RendererProps> }>;

// One dynamic import per renderer id (the tool id in backend tools/<id>/tool.json)
export const rendererLoaders: Record<string, Loader> = {
  mermaid: () => import("./mermaid"),
  abcjs: () => import("./abcjs"),
  mol3d: () => import("./mol3d"),
  leaflet: () => import("./leaflet"),
  jsxgraph: () => import("./jsxgraph"),
  excalidraw: () => import("./excalidraw"),
};

// True when a renderer id is known
export function hasRenderer(id: string): boolean {
  return Object.prototype.hasOwnProperty.call(rendererLoaders, id);
}

