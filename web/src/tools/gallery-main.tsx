// Gallery of every browser tool template (web/tools-gallery.html), used by scripts/check_tools_gallery.py.
// ?tool=<id> shows one tool, &from=<n>&to=<n> a slice of its templates.
import { createRoot } from "react-dom/client";
import specs from "./__fixtures__/browserSpecs.json";
import { BrowserArtifact } from "./renderers/BrowserArtifact";
import type { BrowserDoc } from "./renderers/types";
import "../styles/hub.css";

const params = new URLSearchParams(location.search);
const tool = params.get("tool") ?? "";
const from = Number(params.get("from") ?? 0);
const to = Number(params.get("to") ?? 999);
const docs = (specs as BrowserDoc[]).filter((d) => !tool || d.renderer === tool).slice(from, to);

function Gallery() {
  return (
    <main style={{ maxWidth: 960, margin: "0 auto", padding: "1rem", display: "grid", gap: "2rem" }}>
      <h1>Browser tools gallery{tool ? `: ${tool}` : ""}</h1>
      {docs.map((doc) => (
        <section key={doc.renderer + doc.template} data-gallery-item={`${doc.renderer}.${doc.template}`}>
          <h2 style={{ fontSize: "1rem" }}>{doc.renderer} · {doc.template}</h2>
          <BrowserArtifact doc={doc} />
        </section>
      ))}
    </main>
  );
}

createRoot(document.getElementById("root") as HTMLElement).render(<Gallery />);
