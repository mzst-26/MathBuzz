// Development gallery of the scene kit (web/kit-gallery.html, dev server only): one card per recipe, drawn from the
// example bank, to look at layouts in every theme. ?theme=dark|light  ?preset=<id>  ?only=<recipe or example id>
// ?beat=first|mid|last (default last)  ?all=1 (every example, not one per recipe)
import { createRoot } from "react-dom/client";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/inter";
import "@fontsource/stix-two-text";
import "katex/dist/katex.min.css";
import "../styles/hub.css";
import { fillRecipe, RECIPES, SceneView } from "./index";

const qs = new URLSearchParams(location.search);
const root = document.documentElement;
root.style.setProperty("--f-ui", '"Inter Variable",system-ui,sans-serif');
root.style.setProperty("--f-head", '"Newsreader Variable","STIX Two Text",Georgia,serif');
if (qs.get("theme") === "dark" || qs.get("theme") === "light") root.setAttribute("data-theme", qs.get("theme")!);
if (qs.get("preset")) root.setAttribute("data-preset", qs.get("preset")!);

const files = import.meta.glob("./examples/examples/*.json", { eager: true }) as Record<string, { examples: { id: string; recipe: string; title?: string; slots: unknown }[] }>;
const all = Object.values(files).flatMap((f) => f.examples);
const only = qs.get("only");
let list = qs.get("all") ? all : RECIPES.map((r) => all.find((e) => e.recipe === r.id)!).filter(Boolean);
if (only) list = all.filter((e) => e.recipe === only || e.id === only);

function Card({ id, recipe, title, slots }: { id: string; recipe: string; title?: string; slots: unknown }) {
  const out = fillRecipe(recipe, slots);
  if (!out.spec) return <section className="card"><h3>{id}</h3><p>{out.issues.join("; ")}</p></section>;
  const n = Array.isArray(out.spec.beats) ? out.spec.beats.length : 1;
  const b = qs.get("beat") === "first" ? 0 : qs.get("beat") === "mid" ? Math.floor((n - 1) / 2) : n - 1;
  return (
    <section className="gal-card" data-id={id} style={{ border: "1px solid var(--line)", borderRadius: 12, padding: 10, margin: "0 0 18px", background: "var(--bg)" }}>
      <h3 style={{ margin: "0 0 6px", fontSize: "1rem" }}>{recipe} <small style={{ color: "var(--mute)" }}>· {id}</small></h3>
      <SceneView spec={out.spec} beat={b} animate={false} title={title} />
      <p style={{ fontSize: ".85rem", color: "var(--mute)", margin: "6px 0 0" }}>{String(out.spec.beats?.[b]?.say ?? "")}</p>
    </section>
  );
}
createRoot(document.getElementById("root")!).render(
  <main style={{ maxWidth: 1100, margin: "0 auto", padding: 16, fontFamily: "var(--f-ui)", color: "var(--ink)", background: "var(--bg)" }}>
    <h1 style={{ fontFamily: "var(--f-head)" }}>Scene kit: {list.length} scenes</h1>
    {list.map((e) => <Card key={e.id} {...e} />)}
  </main>,
);
