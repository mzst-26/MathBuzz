//the figure layout helper: boxes sized to their text, merged edges, arrowheads on box borders and edge labels
//placed off the boxes, used by the cycle and flow visuals
export { cycleLayout, graphKind } from "./cycle";
export { flowLayout, layerNodes } from "./flow";
export { estimateWidth, fitText, isPlainLabel, wrapWords, type Fitted, type Measure } from "./text";
export { mergeEdges, type GEdge, type MergedEdge } from "./edges";
export { placeLabels, type LabelReq, type PlacedLabel } from "./labels";
export { pointsAttr, type Pt, type Rect } from "./geom";
export type { EdgeGeo, GNode, GraphLayout, LayoutInput, NodeBox } from "./types";
