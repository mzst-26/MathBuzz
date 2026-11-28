//shapes shared by the cycle and flow layouts and the components that draw them
import type { Pt, Rect } from "./geom";
import type { GEdge } from "./edges";
import type { Fitted, Measure } from "./text";

export interface GNode {
  id: string;
  label: string;
  icon?: string;
}

export interface LayoutInput {
  nodes: GNode[];
  edges: GEdge[];
  //figure width in css px
  width: number;
  measure: Measure;
  //the display preset text factor (css --ck)
  ck?: number;
  direction?: "lr" | "tb";
}

export interface NodeBox {
  id: string;
  label: string;
  index: number;
  rect: Rect;
  //where the text block sits (centred inside it)
  textRect: Rect;
  text: Fitted;
  icon: Rect | null;
}

export type Seg = [Pt, Pt, Pt, Pt];

export interface EdgeGeo {
  from: string;
  to: string;
  d: string;
  //the curve as cubic pieces from the source to the target
  segs: Seg[];
  //the piece that carries the label
  p: Seg;
  //the arrow tip, on the border of the target box
  tip: Pt;
  head: Pt[];
  headLen: number;
  label: string;
  title: string;
  text: Fitted | null;
  //the label pill, or null when there is no label or it was dropped
  labelRect: Rect | null;
  dropped: boolean;
  //a straight line inside a cycle between nodes that are not neighbours
  chord: boolean;
  //an edge that goes back against the flow
  back: boolean;
}

export interface GraphLayout {
  kind: "cycle" | "flow";
  direction: "lr" | "tb" | "ring";
  width: number;
  height: number;
  boxes: NodeBox[];
  edges: EdgeGeo[];
  //label padding inside the pill
  pad: { x: number; y: number };
  stroke: number;
}
