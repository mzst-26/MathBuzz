// Pure helpers for the map renderer: colour bins, continent bounds and grid lines (unit tested without Leaflet).
import { listOf, numberOf, textOf } from "./types";

export interface Country {
  iso3: string;
  name: string;
  continent: string;
  rings: [number, number][][];
}

export const SEQUENTIAL = ["#eff3ff", "#bdd7e7", "#6baed6", "#3182bd", "#08519c"];
export const DIVERGING = ["#ca0020", "#f4a582", "#f2f2f2", "#92c5de", "#0571b0"];

// The countries of the bundled GeoJSON with their outer rings as [lon, lat] lists
export function readCountries(geo: unknown): Country[] {
  const out: Country[] = [];
  for (const f of listOf((geo as { features?: unknown })?.features)) {
    const props = (f.properties ?? {}) as Record<string, unknown>;
    const geom = (f.geometry ?? {}) as { type?: string; coordinates?: unknown };
    const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? listOf(geom.coordinates) : [];
    const rings: [number, number][][] = [];
    for (const poly of polys) {
      const outer = listOf<[number, number][]>(poly)[0];
      if (outer) {
        rings.push(outer);
      }
    }
    out.push({ iso3: textOf(props.iso3), name: textOf(props.name), continent: textOf(props.continent), rings });
  }
  return out;
}

export interface Bins {
  colours: string[];
  edges: number[];
}

// Five equal bins between the smallest and largest value; diverging scales are centred on zero when values cross it
export function makeBins(values: number[], diverging: boolean): Bins {
  const colours = diverging ? DIVERGING : SEQUENTIAL;
  if (values.length === 0) {
    return { colours, edges: [0, 0, 0, 0, 0, 0] };
  }
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (diverging && low < 0 && high > 0) {
    const m = Math.max(-low, high);
    low = -m;
    high = m;
  }
  if (high === low) {
    high = low + 1;
  }
  const edges: number[] = [];
  for (let i = 0; i <= 5; i++) {
    edges.push(low + ((high - low) * i) / 5);
  }
  return { colours, edges };
}

export function binColour(value: number, bins: Bins): string {
  for (let i = 0; i < 5; i++) {
    if (value <= bins.edges[i + 1] + 1e-12) {
      return bins.colours[i];
    }
  }
  return bins.colours[4];
}

// The [[south, west], [north, east]] box around a continent, or the inhabited world
export function focusBounds(countries: Country[], focus: string): [[number, number], [number, number]] {
  if (!focus || focus === "World") {
    return [[-56, -170], [76, 180]];
  }
  let south = 90;
  let north = -90;
  let west = 180;
  let east = -180;
  for (const c of countries) {
    if (c.continent !== focus) {
      continue;
    }
    for (const ring of c.rings) {
      for (const [lon, lat] of ring) {
        // far islands and Russia east of 180 would stretch the view, keep the main land mass
        if (focus === "Europe" && (lon < -25 || lon > 45 || lat < 34 || lat > 71.5)) {
          continue;
        }
        if (focus === "Oceania" && lon < 100) {
          continue;
        }
        south = Math.min(south, lat);
        north = Math.max(north, lat);
        west = Math.min(west, lon);
        east = Math.max(east, lon);
      }
    }
  }
  if (south > north) {
    return [[-56, -170], [76, 180]];
  }
  return [[south, west], [north, east]];
}

// Latitude and longitude lines every step degrees
export function gridLines(step: number): { lat: number[]; lon: number[] } {
  const lat: number[] = [];
  const lon: number[] = [];
  for (let v = -90 + step; v < 90; v += step) {
    lat.push(v);
  }
  for (let v = -180; v <= 180; v += step) {
    lon.push(v);
  }
  return { lat, lon };
}

export const SPECIAL_LINES: [string, number][] = [
  ["Arctic Circle", 66.56], ["Tropic of Cancer", 23.44], ["Equator", 0], ["Tropic of Capricorn", -23.44], ["Antarctic Circle", -66.56],
];

// A short number for a legend
export function shortNumber(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1e9) {
    return `${(value / 1e9).toFixed(1)} bn`;
  }
  if (abs >= 1e6) {
    return `${(value / 1e6).toFixed(1)} m`;
  }
  if (abs >= 1000) {
    return Math.round(value).toLocaleString("en-GB");
  }
  return String(Math.round(value * 10) / 10);
}

// The values of a choropleth spec by iso3 code
export function valueMap(spec: Record<string, unknown>): Map<string, number> {
  const map = new Map<string, number>();
  for (const item of listOf(spec.values)) {
    map.set(textOf(item.iso3), numberOf(item.value));
  }
  return map;
}
