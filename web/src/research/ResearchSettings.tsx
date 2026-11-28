// The web research switch with a plain explanation of what leaves the computer. Off until the learner turns it on.
import { useEffect, useState } from "react";
import { researchApi, type ResearchApi, type ResearchSettings as Settings } from "./api";
import "./research.css";

export function ResearchSettings({ api = researchApi }: { api?: ResearchApi }) {
  const [data, setData] = useState<Settings | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { api.settings().then(setData).catch(() => setError("Could not load the setting.")); }, [api]);

  async function toggle(next: boolean) {
    setBusy(true); setError("");
    try { setData(await api.setWeb(next)); } catch { setError("Could not save the setting."); }
    setBusy(false);
  }
  if (!data) return <p className="rs-note">{error || "Loading..."}</p>;
  return (
    <section className="rs" aria-labelledby="rs-title">
      <h3 id="rs-title">Look things up on the web</h3>
      <label className="rs-switch">
        <input type="checkbox" role="switch" checked={data.webEnabled} disabled={busy} onChange={(e) => toggle(e.target.checked)} />
        <span><b>{data.webEnabled ? "On" : "Off"}</b> {data.webEnabled ? "· trusted sites, only when your materials are not enough" : "· nothing leaves this computer"}</span>
      </label>
      <div className="rs-privacy">
        <p>Only a short search phrase is sent; your files, notes and answers are never sent. Pages read become sources you can check.</p>
        <details>
          <summary>Trusted sites ({data.sites.length})</summary>
          <ul>{data.sites.map((s) => <li key={s.domain}><strong>{s.name}</strong> <span className="rs-mute">{s.domain} · {s.label}</span></li>)}</ul>
        </details>
      </div>
      {error && <p role="alert" className="rs-err">{error}</p>}
    </section>
  );
}
