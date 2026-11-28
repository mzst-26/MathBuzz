// Standalone preview of the Read Aloud controls and settings panel (web/readaloud-preview.html) for screenshots
import { createRoot } from "react-dom/client";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/inter";
import "../styles/hub.css";
import { ReadAloudControls, type ControlsProps } from "./ReadAloudBar";
import { ReadAloudSettingsHost } from "./ReadAloudSettingsHost";
import { openReadAloudSettings } from "./prefs";

document.documentElement.style.setProperty("--f-body", '"Newsreader Variable",Georgia,serif');
document.documentElement.style.setProperty("--f-ui", '"Inter Variable",system-ui,sans-serif');
const qs = new URLSearchParams(location.search);
if (qs.get("theme") === "dark" || qs.get("theme") === "light") document.documentElement.setAttribute("data-theme", qs.get("theme")!);

const noop = () => {};
const base: ControlsProps = {
  active: false, paused: false, index: 0, total: 0, rate: 1, needsVoice: false, canPlay: true, label: "Read aloud controls",
  onPlayPause: noop, onStop: noop, onSkip: noop, onRate: noop, onSettings: openReadAloudSettings,
};
const CASES: [string, Partial<ControlsProps>][] = [
  ["Idle", {}],
  ["Reading, sentence 3 of 8, 0.8x", { active: true, index: 2, total: 8, rate: 0.8 }],
  ["Paused, sentence 1 of 5, 1.15x", { active: true, paused: true, index: 0, total: 5, rate: 1.15 }],
  ["No voice installed", { needsVoice: true, canPlay: false }],
];

createRoot(document.getElementById("root")!).render(
  <main style={{ maxWidth: 760, margin: "0 auto", padding: 16 }}>
    <h1 style={{ fontSize: "1.4rem" }}>Read Aloud controls preview</h1>
    {CASES.map(([name, over]) => (
      <section key={name} style={{ margin: "16px 0" }}>
        <p className="small mute" style={{ margin: "0 0 4px" }}>{name}</p>
        <div className="step" style={{ border: "1px solid var(--line)", borderRadius: 8, padding: "8px 12px" }}>
          <ReadAloudControls {...base} {...over} />
          <p className={over.active && !over.paused ? "reading" : ""}>The agent chooses an action, the environment answers with a reward and a new state, and the loop repeats.</p>
        </div>
      </section>
    ))}
    <button type="button" id="open" onClick={openReadAloudSettings}>Open Read Aloud settings</button>
    <ReadAloudSettingsHost />
  </main>,
);
