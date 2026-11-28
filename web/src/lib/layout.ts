// Layered layout for the knowledge path: each concept sits one row below its deepest prerequisite.
// Pure and deterministic so it can be unit-tested and stays stable as mastery changes.

export interface LNode { id: string; position: number }
export interface LEdge { src: string; dst: string }
export interface Placed { id: string; x: number; y: number; level: number }

export function levels(nodes: LNode[], edges: LEdge[]): Map<string, number> {
  const ids = new Set(nodes.map((n) => n.id));
  const preds = new Map<string, string[]>();
  for (const e of edges) if (ids.has(e.src) && ids.has(e.dst)) preds.set(e.dst, [...(preds.get(e.dst) ?? []), e.src]);
  const level = new Map<string, number>();
  const visiting = new Set<string>();
  const visit = (id: string): number => {
    if (level.has(id)) return level.get(id)!;
    if (visiting.has(id)) return 0; // defensive against cycles
    visiting.add(id);
    const l = Math.max(-1, ...(preds.get(id) ?? []).map(visit)) + 1;
    visiting.delete(id);
    level.set(id, l);
    return l;
  };
  nodes.forEach((n) => visit(n.id));
  return level;
}

export function layout(nodes: LNode[], edges: LEdge[], width: number, rowGap = 96, colMin = 150): Placed[] {
  const lv = levels(nodes, edges);
  const rows = new Map<number, LNode[]>();
  for (const n of [...nodes].sort((a, b) => a.position - b.position)) {
    const l = lv.get(n.id) ?? 0;
    rows.set(l, [...(rows.get(l) ?? []), n]);
  }
  // order each row by the mean x of its prerequisites to reduce crossings (one sweep is enough here)
  const placed = new Map<string, Placed>();
  const sortedLevels = [...rows.keys()].sort((a, b) => a - b);
  for (const l of sortedLevels) {
    const row = rows.get(l)!;
    const pref = (n: LNode) => {
      const ps = edges.filter((e) => e.dst === n.id && placed.has(e.src)).map((e) => placed.get(e.src)!.x);
      return ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length : Number.POSITIVE_INFINITY;
    };
    row.sort((a, b) => pref(a) - pref(b) || a.position - b.position);
    const cols = Math.max(1, Math.min(row.length, Math.floor(width / colMin)));
    row.forEach((n, i) => {
      const r = Math.floor(i / cols);
      const c = i % cols;
      const inRow = Math.min(cols, row.length - r * cols);
      const span = width / inRow;
      placed.set(n.id, { id: n.id, x: span * c + span / 2, y: 0, level: l + r * 0.62 });
    });
  }
  // convert fractional levels (wrapped rows) into y positions
  const distinct = [...new Set([...placed.values()].map((p) => p.level))].sort((a, b) => a - b);
  for (const p of placed.values()) p.y = 48 + distinct.indexOf(p.level) * rowGap;
  return nodes.map((n) => placed.get(n.id)!);
}
