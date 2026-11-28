//cleaning up the edges a model wrote: no self loops, no duplicates, no labels that only repeat a node name

export interface GEdge {
  from: string;
  to: string;
  label?: string;
}

export interface MergedEdge {
  from: string;
  to: string;
  //what is drawn on the figure
  label: string;
  //every label the model gave, for the accessible title
  title: string;
  count: number;
  //true when there is also an edge the other way
  twin: boolean;
}

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "");

//merge edges between the same ordered pair into one edge with a combined label
export function mergeEdges(edges: GEdge[], nodeLabels: Map<string, string>): MergedEdge[] {
  const byKey = new Map<string, { e: MergedEdge; shown: string[]; all: string[] }>();
  const order: string[] = [];
  for (const e of edges) {
    if (!nodeLabels.has(e.from) || !nodeLabels.has(e.to) || e.from === e.to) {
      continue;
    }
    const key = `${e.from}>${e.to}`;
    let entry = byKey.get(key);
    if (!entry) {
      entry = { e: { from: e.from, to: e.to, label: "", title: "", count: 0, twin: false }, shown: [], all: [] };
      byKey.set(key, entry);
      order.push(key);
    }
    entry.e.count += 1;
    const label = String(e.label ?? "").replace(/\s+/g, " ").trim();
    if (!label) {
      continue;
    }
    if (!entry.all.includes(label)) {
      entry.all.push(label);
    }
    //a label that only names one of the two ends adds nothing to the picture
    const n = norm(label);
    const repeatsNode = n === norm(nodeLabels.get(e.from) ?? "") || n === norm(nodeLabels.get(e.to) ?? "");
    if (!repeatsNode && !entry.shown.includes(label)) {
      entry.shown.push(label);
    }
  }
  const out: MergedEdge[] = [];
  for (const key of order) {
    const entry = byKey.get(key)!;
    entry.e.label = entry.shown.join(" / ");
    entry.e.title = entry.all.join(" / ");
    entry.e.twin = byKey.has(`${entry.e.to}>${entry.e.from}`);
    out.push(entry.e);
  }
  return out;
}
