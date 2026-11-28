// The Installs page: everything that can be installed, by group, each with an Install button, plus one button for
// the starter set. On a narrow screen the rows stack.
import { useCallback, useEffect, useState } from "react";
import { hardwareApi, installApi, jobEnded, sizeText, type InstallCatalogue, type InstallEntry, type InstallJob, type HardwareInfo } from "./api";
import { followJob } from "./installView";
import { Precheck } from "./Precheck";
import { InstallButton } from "./InstallButton";
import "./install.css";

const GROUP_ORDER = ["Runtimes", "Voices", "Models", "Tools"];

export function groupEntries(entries: InstallEntry[]): { group: string; items: InstallEntry[] }[] {
  const groups: { group: string; items: InstallEntry[] }[] = [];
  for (const name of GROUP_ORDER) {
    const items = entries.filter((e) => e.group === name);
    if (items.length) groups.push({ group: name, items });
  }
  for (const e of entries) {
    if (!GROUP_ORDER.includes(e.group) && !groups.some((g) => g.group === e.group)) {
      groups.push({ group: e.group, items: entries.filter((x) => x.group === e.group) });
    }
  }
  return groups;
}

// What the starter set still has to download, in megabytes
export function starterRemaining(cat: InstallCatalogue): { ids: string[]; mb: number } {
  const ids: string[] = [];
  let mb = 0;
  for (const id of cat.starter.ids) {
    const e = cat.components.find((c) => c.id === id);
    if (e && !e.installed) {
      ids.push(id);
      mb += e.sizeMb;
    }
  }
  return { ids, mb };
}

export function InstallRow({ entry, onChange }: { entry: InstallEntry; onChange?: (e: InstallEntry) => void }) {
  return (
    <li className="la-inst-row" data-installed={entry.installed ? "yes" : "no"}>
      <div className="la-inst-info">
        <strong>{entry.name}{entry.installed && <span className="la-inst-tick" aria-label="installed">✓</span>}</strong>
        <span className="la-inst-sum">{entry.summary}</span>
      </div>
      <div className="la-inst-foot">
        <span className="la-inst-size" title={[entry.licence, entry.version ? `version ${entry.version}` : ""].filter(Boolean).join(" · ")}>{sizeText(entry.sizeMb)}</span>
        <InstallButton id={entry.id} entry={entry} onChange={onChange} hideSize />
      </div>
    </li>
  );
}

// "This computer": GPU, memory, cores and how much of the loaded model sits in GPU memory
export function HardwareCard({ hw }: { hw: HardwareInfo }) {
  const model = hw.ollama[0];
  const gpu = hw.gpu === "none" ? "No GPU found (runs on the CPU)" : `${hw.gpuName} (${hw.gpu})`;
  const mem = hw.gpu === "metal" ? `${hw.ramGb} GB unified memory` : `${hw.vramGb || "?"} GB GPU memory · ${hw.ramGb} GB RAM`;
  return (
    <div className="la-inst-hero" aria-label="This computer">
      <span className="la-inst-chip"><b>This computer</b></span>
      <span className="la-inst-chip">{gpu}</span>
      <span className="la-inst-chip">{mem}</span>
      <span className="la-inst-chip">{hw.cpuCores} CPU cores</span>
      {model ? <span className="la-inst-chip">{model.gpuPercent > 0 ? `AI runs on GPU (${model.gpuPercent}% of model in GPU memory)` : "AI runs on the CPU"}</span> : null}
    </div>
  );
}

export function InstallsPage({ initial }: { initial?: InstallCatalogue }) {
  const [cat, setCat] = useState<InstallCatalogue | null>(initial ?? null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const [tab, setTab] = useState("");
  const [checking, setChecking] = useState(false);
  const [starter, setStarter] = useState<InstallJob | null>(null);
  const [gen, setGen] = useState(0);
  const [asking, setAsking] = useState(false);
  const [hw, setHw] = useState<HardwareInfo | null>(null);
  useEffect(() => { hardwareApi.get().then(setHw).catch(() => {}); }, []);

  const load = useCallback(async () => {
    setError("");
    setChecking(true);
    try {
      setCat(await installApi.list());
      setGen((g) => g + 1);   // cards start again from the fresh state (and follow any running job)
    } catch (e) {
      setError(e instanceof Error ? e.message : "The list could not be loaded.");
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => { if (!initial) load(); }, [initial, load]);

  const startStarter = async () => {
    if (!cat) return;
    setStarting(true);
    try {
      const job = await installApi.start(starterRemaining(cat).ids);
      setStarter(job);
      await load();
      await followJob(job, { fetchJob: installApi.job, sleep: (ms) => new Promise((r) => setTimeout(r, ms)), onUpdate: setStarter, cancelled: () => false });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "The install could not start.");
    } finally {
      setStarting(false);
    }
  };

  if (!cat) {
    return <section className="la-installs">{error ? <p role="alert" className="la-inst-err">{error}</p> : <p className="la-inst-mute">Looking at this computer…</p>}</section>;
  }
  const rest = starterRemaining(cat);
  const osName = { macos: "macOS", linux: "Linux", windows: "Windows" }[cat.env.os];
  const groups = groupEntries(cat.components);
  const shown = groups.find((g) => g.group === tab) ?? groups[0];
  const done = cat.components.filter((c) => c.installed).length;
  return (
    <section className="la-installs" aria-labelledby="la-installs-title">
      <header className="la-installs-top">
        <h2 id="la-installs-title">Installs</h2>
        <button type="button" className="la-inst-btn la-inst-check" onClick={load} disabled={checking} aria-busy={checking}>
          <span className="la-inst-spin" aria-hidden="true" />{checking ? "Checking…" : "Check again"}
        </button>
      </header>
      <div className="la-inst-hero">
        <span className="la-inst-chip">{osName}</span>
        <span className="la-inst-chip">{cat.env.memoryGb} GB memory</span>
        <span className="la-inst-chip">{done} of {cat.components.length} installed</span>
        <span className="la-inst-chip mute">Free · local · nothing installs until you click</span>
      </div>
      {hw ? <HardwareCard hw={hw} /> : null}
      {error ? <p role="alert" className="la-inst-err">{error}</p> : null}
      {rest.ids.length > 0 || (starter && !jobEnded(starter)) ? (
        <div className="la-inst-starter">
          <div><b>Starter set</b>
            {starter && !jobEnded(starter)
              ? <span role="status" aria-live="polite">Installing… {Math.round(starter.percent)}%<progress max={100} value={starter.percent} /></span>
              : <span>{rest.ids.length} {rest.ids.length === 1 ? "part" : "parts"} for this computer · {sizeText(rest.mb)}</span>}
          </div>
          {asking && !starting ? <Precheck sizeMb={rest.mb} onGo={() => { setAsking(false); void startStarter(); }} onCancel={() => setAsking(false)} /> :
          <button type="button" className="la-inst-btn pri" onClick={() => setAsking(true)} disabled={starting || (!!starter && !jobEnded(starter))}>
            {starter && !jobEnded(starter) ? "Installing…" : starting ? "Starting…" : "Install all"}
          </button>}
        </div>
      ) : null}
      <div className="la-inst-tabs" role="tablist" aria-label="Kinds">
        {groups.map((g) => (
          <button key={g.group} type="button" role="tab" aria-selected={g.group === shown?.group} onClick={() => setTab(g.group)}>
            {g.group}<small>{g.items.filter((i) => i.installed).length}/{g.items.length}</small>
          </button>
        ))}
      </div>
      {shown && (
        <ul className="la-inst-list" role="tabpanel" aria-label={shown.group}>
          {[...shown.items].sort((x, y) => Number(x.installed) - Number(y.installed)).map((e) => <InstallRow key={`${e.id}:${gen}`} entry={e} />)}
        </ul>
      )}
    </section>
  );
}
