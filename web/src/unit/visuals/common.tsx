//pieces shared by the visual templates: colours, the width hook, the figure wrapper, labels over an SVG and icons
import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import type { Tone, VNode, Visual } from "../../lib/module";
import { domMeasure, readCk } from "../../lib/graph/measure";
import type { Measure } from "../../lib/graph";
import { Md, mdHtml, plainText } from "../md";

export const PAL = ["var(--teal)", "var(--acc)", "var(--c3)", "var(--c5)", "var(--c4)", "var(--blue)"];
//the hub.js line palette order
export const LINE_PAL = ["var(--c2)", "var(--c1)", "var(--c3)", "var(--c5)", "var(--c4)", "var(--red)"];
export const TONE: Record<string, string> = Object.assign(Object.create(null), { good: "var(--green)", bad: "var(--red)", start: "var(--c5)", goal: "var(--teal)", accent: "var(--accent)", neutral: "var(--edge)" });

export function toneColour(t: Tone | undefined, i: number): string {
  if (t && TONE[t]) {
    return TONE[t];
  }
  return PAL[i % PAL.length];
}

export const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));
export const cleanId = (s: string) => s.replace(/[^A-Za-z0-9_-]/g, "");
export const pt = (s: string | undefined) => plainText(s ?? "");
export const f1 = (n: number) => n.toFixed(1);

//width of an element in css px, kept current with a ResizeObserver (hub.js Hub.observe)
export function useWidth<T extends HTMLElement>(initial = 520): [React.RefObject<T | null>, number] {
  const ref = useRef<T | null>(null);
  const [w, setW] = useState(initial);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) {
      return;
    }
    const read = () => {
      const nw = Math.round(el.clientWidth);
      if (nw > 0) {
        setW((old) => (Math.abs(old - nw) >= 1 ? nw : old));
      }
    };
    read();
    if (typeof ResizeObserver === "undefined") {
      return;
    }
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

export interface FigureEnv {
  width: number;
  ck: number;
  measure: Measure;
}

//width, preset text factor and a text measure that follows the real font; all three are renewed when the fonts
//finish loading or the display preset changes
export function useFigureEnv<T extends HTMLElement>(initial = 520): [React.RefObject<T | null>, FigureEnv] {
  const [ref, width] = useWidth<T>(initial);
  const [epoch, setEpoch] = useState(0);
  useEffect(() => {
    const bump = () => setEpoch((e) => e + 1);
    addEventListener("hub:preset", bump);
    let alive = true;
    document.fonts?.ready.then(() => {
      if (alive) {
        bump();
      }
    }).catch(() => undefined);
    return () => {
      alive = false;
      removeEventListener("hub:preset", bump);
    };
  }, []);
  const [env, setEnv] = useState<{ epoch: number; ck: number; measure: Measure }>(() => ({ epoch: 0, ck: readCk(), measure: domMeasure() }));
  if (env.epoch !== epoch) {
    setEnv({ epoch, ck: readCk(), measure: domMeasure() });
  }
  return [ref, { width, ck: env.ck, measure: env.measure }];
}

export function Figure({ label, alt, children, className, style }: { label: string; alt: string; children: ReactNode; className?: string; style?: CSSProperties }) {
  const id = cleanId(useId());
  return (
    <>
      <div className={`vfig ${className ?? ""}`} role="img" aria-label={label} aria-describedby={`${id}-d`} style={style}>{children}</div>
      <p className="sr" id={`${id}-d`}>{alt}</p>
    </>
  );
}

type Anchor = "c" | "t" | "b" | "l" | "r";

//an HTML label placed over an SVG (so it can hold KaTeX); (x, y) is the anchor point
export function Lab({ x, y, text, color, anchor = "c", size = 15, bold = true }: { x: number; y: number; text: string; color?: string; anchor?: Anchor; size?: number; bold?: boolean }) {
  let tx = "-50%";
  let ty = "-50%";
  if (anchor === "t") {
    ty = "0%";
  } else if (anchor === "b") {
    ty = "-100%";
  } else if (anchor === "l") {
    tx = "0%";
  } else if (anchor === "r") {
    tx = "-100%";
  }
  const style: CSSProperties = { left: x, top: y, transform: `translate(${tx}, ${ty})`, color, fontSize: `calc(${size}px * var(--ck))`, fontWeight: bold ? 700 : 500 };
  return <span className="vlab" style={style} dangerouslySetInnerHTML={{ __html: mdHtml(text, true) }} />;
}

//definition cards, also shown under a cycle or flow
export const cardCols = (n: number) => (n <= 3 ? n : n === 4 ? 2 : 3);

export function CardsBelow({ v }: { v: Visual }) {
  if (!v.cards?.length) {
    return null;
  }
  return (
    <div className="vchips" style={{ ["--cols" as string]: cardCols(v.cards.length) }}>
      {v.cards.map((c, i) => (
        <div className="vchip" key={i}><Md as="b" inline text={c.title} /><Md inline text={c.text} /></div>
      ))}
    </div>
  );
}

//icons drawn in a 32 by 32 box at x, y
export function Icon({ kind, x, y, color, s = 32 }: { kind: VNode["icon"]; x: number; y: number; color: string; s?: number }) {
  const k = s / 32;
  const g = (children: ReactNode) => <g transform={`translate(${f1(x)} ${f1(y)}) scale(${k.toFixed(3)})`} aria-hidden="true">{children}</g>;
  switch (kind) {
    case "agent":
      return g(<><circle cx="16" cy="8" r="7.5" fill={color} /><rect x="6" y="17" width="20" height="15" rx="6" fill={color} /></>);
    case "person":
      return g(<><circle cx="16" cy="9" r="7" fill={color} /><path d="M3 32c0-9 6-14 13-14s13 5 13 14z" fill={color} /></>);
    case "world":
      return g(<><path d="M0 30 L11 12 L19 22 L24 17 L32 30z" fill="var(--blue)" /><circle cx="26" cy="7" r="5" fill={color} /></>);
    case "data":
      return g(<><ellipse cx="16" cy="6" rx="12" ry="4.5" fill={color} /><path d="M4 6v20c0 2.5 5.4 4.5 12 4.5s12-2 12-4.5V6c0 2.5-5.4 4.5-12 4.5S4 8.5 4 6z" fill={color} opacity=".75" /><path d="M4 16c0 2.5 5.4 4.5 12 4.5s12-2 12-4.5" fill="none" stroke="var(--vbg)" strokeWidth="1.6" /></>);
    case "model":
      return g(<><path d="M6 8L16 16L6 24M16 16L26 8M16 16L26 24M6 8L6 24" stroke={color} strokeWidth="2" fill="none" /><circle cx="6" cy="8" r="4" fill={color} /><circle cx="6" cy="24" r="4" fill={color} /><circle cx="16" cy="16" r="4.5" fill={color} /><circle cx="26" cy="8" r="4" fill={color} /><circle cx="26" cy="24" r="4" fill={color} /></>);
    case "doc":
      return g(<><path d="M6 1h14l7 7v23H6z" fill={color} /><path d="M20 1v7h7" fill="var(--vbg)" opacity=".55" /><path d="M10 15h12M10 20h12M10 25h8" stroke="var(--vbg)" strokeWidth="2" /></>);
    case "gear": {
      const teeth = [];
      for (let i = 0; i < 8; i++) {
        teeth.push(<rect key={i} x="13.5" y="0" width="5" height="8" rx="1" fill={color} transform={`rotate(${i * 45} 16 16)`} />);
      }
      return g(<>{teeth}<circle cx="16" cy="16" r="10.5" fill={color} /><circle cx="16" cy="16" r="4.5" fill="var(--vbg)" /></>);
    }
    default:
      return null;
  }
}
