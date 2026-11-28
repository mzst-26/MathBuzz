// Map renderer: Leaflet with the bundled Natural Earth countries as the only base layer (no tile server). Every
// text shown on the map is set with textContent; legends, tables and lists are React elements.
import { useEffect, useMemo, useRef, useState } from "react";
import type * as Leaflet from "leaflet";
import { binColour, focusBounds, gridLines, makeBins, readCountries, shortNumber, SPECIAL_LINES, valueMap, type Country } from "./leafletData";
import { listOf, numberOf, textOf, type RendererProps } from "./types";

type Item = Record<string, unknown>;
type L = typeof Leaflet;

let loaded: Promise<{ L: L; countries: Country[]; geo: unknown }> | null = null;
function loadMap() {
  if (!loaded) {
    loaded = Promise.all([import("leaflet"), import("./data/countries110m.json"), import("leaflet/dist/leaflet.css")]).then(([l, data]) => {
      const geo = (data as { default?: unknown }).default ?? data;
      return { L: ((l as unknown as { default?: L }).default ?? l) as L, countries: readCountries(geo), geo };
    });
  }
  return loaded;
}

// A span with plain text, for tooltips and popups
function textEl(text: string, strong = ""): HTMLElement {
  const span = document.createElement("span");
  if (strong) {
    const b = document.createElement("strong");
    b.textContent = strong;
    span.appendChild(b);
    if (text) {
      span.appendChild(document.createElement("br"));
    }
  }
  span.appendChild(document.createTextNode(text));
  return span;
}

const LAND = { color: "#8f8a80", weight: 0.6, fillColor: "#ece7dc", fillOpacity: 1 };

interface QuizState {
  index: number;
  right: number;
  last: string;
}

export default function LeafletView({ spec }: RendererProps) {
  const host = useRef<HTMLDivElement>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [quiz, setQuiz] = useState<QuizState>({ index: 0, right: 0, last: "" });
  const quizRef = useRef(quiz);
  quizRef.current = quiz;
  const kind = textOf(spec.kind);
  //a new list on every render would re-run the map effect and rebuild the map in a loop
  const quizList = useMemo(() => listOf<string>(spec.countries), [spec.countries]);

  useEffect(() => {
    let live = true;
    let map: Leaflet.Map | null = null;
    loadMap()
      .then(({ L, countries, geo }) => {
        if (!live || !host.current) {
          return;
        }
        const byIso: Record<string, string> = {};
        for (const c of countries) {
          byIso[c.iso3] = c.name;
        }
        setNames(byIso);
        map = L.map(host.current, { zoomSnap: 0.25, minZoom: 1, maxZoom: 7, worldCopyJump: false });
        map.attributionControl.setPrefix("Leaflet");
        map.attributionControl.addAttribution("Natural Earth");
        const values = valueMap(spec);
        const bins = makeBins([...values.values()], spec.scale === "diverging");
        const groups = new Map<string, string>();
        for (const g of listOf(spec.groups)) {
          for (const iso of listOf<string>(g.countries)) {
            groups.set(iso, textOf(g.colour, "#888888"));
          }
        }
        const compared = new Set(listOf(spec.rows).map((r) => textOf(r.iso3)));
        const continent = kind === "continent" ? textOf(spec.continent) : "";
        const style = (feature?: { properties?: Item }) => {
          const iso = textOf(feature?.properties?.iso3);
          if (kind === "choropleth" && values.has(iso)) {
            return { ...LAND, fillColor: binColour(values.get(iso) as number, bins) };
          }
          if (kind === "regions" && groups.has(iso)) {
            return { ...LAND, fillColor: groups.get(iso) as string, fillOpacity: 0.85 };
          }
          if (kind === "compare" && compared.has(iso)) {
            return { ...LAND, fillColor: "#e8a33d" };
          }
          if (continent && continent !== "World" && textOf(feature?.properties?.continent) === continent) {
            return { ...LAND, fillColor: "#b9d7a8" };
          }
          return LAND;
        };
        const layer = L.geoJSON(geo as GeoJSON.GeoJsonObject, {
          style,
          onEachFeature: (feature, lyr) => {
            const iso = textOf(feature.properties?.iso3);
            const name = textOf(feature.properties?.name);
            if (kind === "quiz") {
              lyr.on("click", () => {
                const q = quizRef.current;
                const target = quizList[q.index];
                if (!target) {
                  return;
                }
                const ok = iso === target;
                setQuiz({ index: q.index + 1, right: q.right + (ok ? 1 : 0), last: ok ? `Right: ${name}.` : `That was ${name}. ${byIso[target] ?? target} is shown in red.` });
                if (!ok) {
                  layer.eachLayer((other) => {
                    const f = (other as Leaflet.GeoJSON & { feature?: { properties?: Item } }).feature;
                    if (textOf(f?.properties?.iso3) === target) {
                      (other as Leaflet.Path).setStyle({ fillColor: "#d64541" });
                    }
                  });
                } else {
                  (lyr as Leaflet.Path).setStyle({ fillColor: "#3c9d5d" });
                }
              });
              return;
            }
            const value = values.has(iso) ? `${shortNumber(values.get(iso) as number)} ${textOf(spec.unit)}` : "";
            lyr.bindTooltip(textEl(value, name), { sticky: true });
            if (kind === "continent" && spec.labels === true && textOf(feature.properties?.continent) === continent) {
              lyr.bindTooltip(textEl(name), { permanent: true, direction: "center", className: "la-br-maplabel" });
            }
          },
        }).addTo(map);
        const focus = textOf(spec.focus) || (kind === "continent" || kind === "capitals" ? textOf(spec.continent) : "World");
        map.fitBounds(focusBounds(countries, kind === "compare" ? "World" : focus));
        if (kind === "compare") {
          const boxes: Leaflet.LatLngBounds[] = [];
          layer.eachLayer((l) => {
            const f = (l as Leaflet.Polygon & { feature?: { properties?: Item } }).feature;
            if (compared.has(textOf(f?.properties?.iso3))) {
              boxes.push((l as Leaflet.Polygon).getBounds());
            }
          });
          if (boxes.length) {
            const all = boxes.reduce((a, b) => a.extend(b), L.latLngBounds(boxes[0].getSouthWest(), boxes[0].getNorthEast()));
            map.fitBounds(all.pad(0.4));
          }
        }
        const places = kind === "points" || kind === "capitals" || kind === "grid" ? listOf(spec.places) : [];
        //markers that sit close together are framed by their own box so their numbers do not overlap
        if (kind === "points" && places.length > 1) {
          const marks = L.latLngBounds(places.map((p) => [numberOf(p.lat), numberOf(p.lon)] as [number, number]));
          map.fitBounds(marks.pad(0.6), { maxZoom: 6 });
        }
        places.forEach((p, i) => {
          const marker = L.circleMarker([numberOf(p.lat), numberOf(p.lon)], { radius: 6, color: "#ffffff", weight: 1.5, fillColor: "#c0392b", fillOpacity: 1 }).addTo(map as Leaflet.Map);
          const name = textOf(p.name);
          if (spec.numbered === true) {
            marker.bindTooltip(textEl(String(i + 1)), { permanent: true, direction: "right", className: "la-br-maplabel" });
          } else if (kind === "capitals" && spec.hideNames !== true) {
            marker.bindTooltip(textEl(name), { permanent: true, direction: "right", className: "la-br-maplabel" });
          }
          marker.bindPopup(textEl(textOf(p.note), spec.numbered === true ? `${i + 1}. ${name} (${textOf(p.date)})` : name));
        });
        for (const route of listOf(spec.routes)) {
          const stops = listOf(route.stops).map((s) => [numberOf(s.lat), numberOf(s.lon)] as [number, number]);
          const colour = /^#[0-9a-fA-F]{6}$/.test(textOf(route.colour)) ? textOf(route.colour) : "#c0392b";
          L.polyline(stops, { color: colour, weight: 3, dashArray: "6 4" }).bindTooltip(textEl(textOf(route.name))).addTo(map);
          listOf(route.stops).forEach((s) => {
            L.circleMarker([numberOf(s.lat), numberOf(s.lon)], { radius: 4, color: colour, fillColor: "#ffffff", fillOpacity: 1, weight: 2 })
              .bindTooltip(textEl(textOf(s.name)), { permanent: true, direction: "top", className: "la-br-maplabel" }).addTo(map as Leaflet.Map);
          });
        }
        if (kind === "grid") {
          const step = Number(textOf(spec.step, "30")) || 30;
          const lines = gridLines(step);
          for (const lat of lines.lat) {
            L.polyline([[lat, -180], [lat, 180]], { color: "#7b8aa0", weight: 0.6, interactive: false }).addTo(map);
          }
          for (const lon of lines.lon) {
            L.polyline([[-85, lon], [85, lon]], { color: "#7b8aa0", weight: 0.6, interactive: false }).addTo(map);
          }
          if (spec.specialLines !== false) {
            for (const [name, lat] of SPECIAL_LINES) {
              L.polyline([[lat, -180], [lat, 180]], { color: "#c0392b", weight: 1.4, dashArray: lat === 0 ? undefined : "5 4" })
                .bindTooltip(textEl(`${name} (${lat}°)`), { sticky: true }).addTo(map);
            }
          }
        }
      })
      .catch(() => live && setError("The map could not be drawn."));
    return () => {
      live = false;
      map?.remove();
    };
  }, [spec, kind, quizList]);

  const values = useMemo(() => valueMap(spec), [spec]);
  const bins = useMemo(() => makeBins([...values.values()], spec.scale === "diverging"), [values, spec.scale]);
  const target = quizList[quiz.index];

  return (
    <div className="la-br-map">
      {kind === "quiz" ? (
        <p className="la-br-quiz" aria-live="polite">
          {target ? <>Click on <strong>{names[target] ?? target}</strong> ({quiz.index + 1} of {quizList.length}). </> : <>Done: {quiz.right} of {quizList.length} right. </>}
          {quiz.last}
        </p>
      ) : null}
      <div ref={host} className="la-br-map-view" role="region" aria-label="Interactive map" />
      {error ? <p className="la-br-error" role="alert">{error}</p> : null}
      {kind === "choropleth" ? (
        <div className="la-br-legend" aria-label="Legend">
          {bins.colours.map((c, i) => (
            <span key={c}><i style={{ background: c }} />{shortNumber(bins.edges[i])} to {shortNumber(bins.edges[i + 1])}</span>
          ))}
          <span><i style={{ background: "#ece7dc" }} />no data</span>
        </div>
      ) : null}
      {kind === "regions" ? (
        <div className="la-br-legend">
          {listOf(spec.groups).map((g, i) => (
            <span key={i}><i style={{ background: /^#[0-9a-fA-F]{6}$/.test(textOf(g.colour)) ? textOf(g.colour) : "#888" }} />{textOf(g.name)}</span>
          ))}
        </div>
      ) : null}
      {kind === "compare" ? (
        <div className="la-br-tablewrap">
          <table className="la-br-table">
            <thead><tr><th>Country</th>{listOf<string>(spec.metrics).map((m, i) => <th key={i}>{textOf(m)}</th>)}</tr></thead>
            <tbody>
              {listOf(spec.rows).map((r, i) => (
                <tr key={i}><td>{names[textOf(r.iso3)] ?? textOf(r.iso3)}</td>{listOf<string>(r.values).map((v, j) => <td key={j}>{textOf(v)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {spec.numbered === true ? (
        <ol className="la-br-events">
          {listOf(spec.places).map((p, i) => (
            <li key={i}><strong>{textOf(p.date)}</strong> {textOf(p.name)}{textOf(p.note) ? `: ${textOf(p.note)}` : ""}</li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}
