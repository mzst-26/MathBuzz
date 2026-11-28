// Widget kind -> component, so a lesson picks its widget with one lookup instead of a growing ternary.
import type { ComponentType } from "react";
import { FunctionWidget } from "./FunctionWidget";
import { FractionWidget, NumberLineWidget } from "./SimpleWidgets";
import { Surface3DWidget, Vectors3DWidget } from "./Vector3DWidget";
import type { Task } from "./api";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type WidgetComponent = ComponentType<{ spec: any; tasks: Task[] }>;

export const WIDGETS: Record<string, WidgetComponent> = {
  function: FunctionWidget,
  fraction: FractionWidget,
  numberline: NumberLineWidget,
  vectors3d: Vectors3DWidget,
  surface3d: Surface3DWidget,
};
