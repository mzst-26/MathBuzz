// Pure maths for the JSXGraph renderer: formulas through lib/expr.ts (no eval), sums and the normal distribution.
import { tryCompile } from "../../lib/expr";
import { listOf, numberOf, textOf } from "./types";

export type Fn = (scope: Record<string, number>) => number;

// A compiled formula in the given variables, or a function that gives NaN
export function formula(text: unknown, vars: string[]): Fn {
  const compiled = tryCompile(textOf(text).replace(/\*\*/g, "^"), vars);
  if (!compiled) {
    return () => NaN;
  }
  return (scope) => compiled(scope);
}

export interface SliderSpec {
  name: string;
  min: number;
  max: number;
  value: number;
  step: number;
}

// The sliders of a spec with names checked again here (one letter, not e or x)
export function slidersOf(spec: Record<string, unknown>): SliderSpec[] {
  const out: SliderSpec[] = [];
  for (const s of listOf(spec.sliders)) {
    const name = textOf(s.name);
    if (!/^[a-df-wyz]$/.test(name)) {
      continue;
    }
    const min = numberOf(s.min);
    const max = numberOf(s.max, min + 1);
    out.push({ name, min, max, value: Math.min(max, Math.max(min, numberOf(s.value, min))), step: numberOf(s.step, 0.1) });
  }
  return out;
}

// A sum of rectangles or trapezia under f from a to b
export function riemann(f: (x: number) => number, a: number, b: number, n: number, rule: string): number {
  const h = (b - a) / n;
  let total = 0;
  for (let i = 0; i < n; i++) {
    const x0 = a + i * h;
    if (rule === "right") {
      total += f(x0 + h) * h;
    } else if (rule === "middle") {
      total += f(x0 + h / 2) * h;
    } else if (rule === "trapezoidal") {
      total += ((f(x0) + f(x0 + h)) / 2) * h;
    } else {
      total += f(x0) * h;
    }
  }
  return total;
}

// The area under f by Simpson's rule with many strips, used as the true value
export function integral(f: (x: number) => number, a: number, b: number, strips = 2000): number {
  const h = (b - a) / strips;
  let total = f(a) + f(b);
  for (let i = 1; i < strips; i++) {
    total += f(a + i * h) * (i % 2 === 0 ? 2 : 4);
  }
  return (total * h) / 3;
}

// The slope of f at x by a central difference
export function slope(f: (x: number) => number, x: number): number {
  const h = 1e-4 * Math.max(1, Math.abs(x));
  return (f(x + h) - f(x - h)) / (2 * h);
}

export function normalPdf(x: number, mean: number, sd: number): number {
  const z = (x - mean) / sd;
  return Math.exp(-0.5 * z * z) / (sd * Math.sqrt(2 * Math.PI));
}

// The error function, Abramowitz and Stegun 7.1.26 (error below 1.5e-7)
export function erf(x: number): number {
  const sign = x < 0 ? -1 : 1;
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return sign * y;
}

// P(lower < X < upper) for a normal distribution
export function normalProbability(lower: number, upper: number, mean: number, sd: number): number {
  const cdf = (v: number) => 0.5 * (1 + erf((v - mean) / (sd * Math.SQRT2)));
  return cdf(upper) - cdf(lower);
}

export function fixed(value: number, digits = 3): string {
  if (!Number.isFinite(value)) {
    return "undefined";
  }
  return value.toFixed(digits).replace(/\.?0+$/, "") || "0";
}

// The circumcentre of a triangle, or NaN when the corners are on one line
export function circumcentre(a: [number, number], b: [number, number], c: [number, number]): [number, number] {
  const d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]));
  const sa = a[0] * a[0] + a[1] * a[1];
  const sb = b[0] * b[0] + b[1] * b[1];
  const sc = c[0] * c[0] + c[1] * c[1];
  const x = (sa * (b[1] - c[1]) + sb * (c[1] - a[1]) + sc * (a[1] - b[1])) / d;
  const y = (sa * (c[0] - b[0]) + sb * (a[0] - c[0]) + sc * (b[0] - a[0])) / d;
  return [x, y];
}

// The orthocentre from the vector identity H = A + B + C - 2O
export function orthocentre(a: [number, number], b: [number, number], c: [number, number]): [number, number] {
  const o = circumcentre(a, b, c);
  return [a[0] + b[0] + c[0] - 2 * o[0], a[1] + b[1] + c[1] - 2 * o[1]];
}
