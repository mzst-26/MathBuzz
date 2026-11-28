// The Tools panel: every integration, whether it is installed (and its version), its licence, what it adds to
// lessons, and an Install button (the command stays available underneath for people who prefer a terminal). Code tools also say whether the OS sandbox can run them.
import { useCallback, useEffect, useState } from "react";
import { InstallButton } from "../install/InstallButton";
import { toolsApi, type ToolCatalogue, type ToolInfo } from "./api";
import "./tools.css";

interface Props {
  // A catalogue to show without fetching (tests, or a parent that already has it)
  initial?: ToolCatalogue;
}

function platformInstall(tool: ToolInfo): string {
  const mac = typeof navigator !== "undefined" && /Mac/i.test(navigator.platform || navigator.userAgent || "");
  return mac ? tool.install.mac : tool.install.linux;
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <button type="button" className="la-tools-copy" onClick={copy} aria-label={`Copy: ${text}`}>
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

export function ToolCard({ tool, sandboxHook, onChange }: { tool: ToolInfo; sandboxHook: boolean; onChange?: () => void }) {
  const command = platformInstall(tool);
  const templateCount = tool.templates.length;
  const needsSandbox = tool.sandbox === "required";
  return (
    <article className="la-tools-card" data-installed={tool.installed ? "yes" : "no"}>
      <header className="la-tools-head">
        <h3>{tool.name}</h3>
        <span className={`la-tools-badge ${tool.installed ? "ok" : ""}`}>
          {tool.installed ? `${tool.runsIn === "browser" ? "Built in" : "Installed"}${tool.version ? " " + tool.version : ""}` : "Not installed"}
        </span>
      </header>
      <p>{tool.adds}</p>
      <p className="small mute">
        {tool.actions.length} action{tool.actions.length === 1 ? "" : "s"} · {templateCount} template
        {templateCount === 1 ? "" : "s"} · {tool.licence} ·{" "}
        <a href={tool.homepage} target="_blank" rel="noreferrer noopener">website</a>
      </p>
      {needsSandbox && tool.installed && !sandboxHook ? (
        <p className="la-tools-warn small">
          This tool runs code, so it only runs inside the OS sandbox, which is not available yet.
        </p>
      ) : null}
      {!tool.installed ? (
        <div className="la-tools-install">
          <InstallButton id={`tool:${tool.id}`} onChange={onChange} />
          <details className="small mute">
            <summary>Install by hand instead</summary>
            <code>{command}</code>
            <CopyButton text={command} />
            {tool.install.notes ? <p className="small mute">{tool.install.notes}</p> : null}
          </details>
        </div>
      ) : null}
    </article>
  );
}

export function ToolsPanel({ initial }: Props) {
  const [catalogue, setCatalogue] = useState<ToolCatalogue | null>(initial ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"ready" | "missing" | "">("");

  const load = useCallback(async (refresh: boolean) => {
    setBusy(true);
    setError("");
    try {
      setCatalogue(await toolsApi.list(refresh));
    } catch (e) {
      setError(e instanceof Error ? e.message : "The tools could not be listed.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (!initial) {
      load(false);
    }
  }, [initial, load]);

  const tools = catalogue?.tools ?? [];
  const installed = tools.filter((t) => t.installed);
  const missing = tools.filter((t) => !t.installed);
  const hook = catalogue?.sandbox.toolHook ?? false;
  //opens on what is missing, the reason most people come here
  const shown = tab || (missing.length ? "missing" : "ready");

  return (
    <section className="la-tools" aria-labelledby="la-tools-title">
      <header className="la-tools-top">
        <h2 id="la-tools-title">Tools</h2>
        <button type="button" className="la-inst-check" onClick={() => load(true)} disabled={busy} aria-busy={busy}>
          <span className="la-inst-spin" aria-hidden="true" />{busy ? "Checking…" : "Check again"}
        </button>
      </header>
      <p className="small mute">
        Free, local programs the tutor and the module builder can use to draw, animate, check maths and run code.
        All are optional. Press Install on one to set it up, or Check again after installing by hand.
      </p>
      {error ? <p className="la-tools-warn" role="alert">{error}</p> : null}
      {catalogue === null && !error ? <p className="mute">Looking for installed tools…</p> : null}
      {tools.length > 0 && (
        <div className="la-inst-tabs" role="tablist" aria-label="Tools">
          <button type="button" role="tab" aria-selected={shown === "ready"} onClick={() => setTab("ready")}>Ready<small>{installed.length}</small></button>
          <button type="button" role="tab" aria-selected={shown === "missing"} onClick={() => setTab("missing")}>Not installed<small>{missing.length}</small></button>
        </div>
      )}
      <div className="la-tools-grid" role="tabpanel">
        {(shown === "ready" ? installed : missing).map((tool) => <ToolCard key={tool.id} tool={tool} sandboxHook={hook} onChange={shown === "missing" ? () => load(true) : undefined} />)}
        {tools.length > 0 && !(shown === "ready" ? installed : missing).length ? <p className="mute small">{shown === "ready" ? "No tools installed yet." : "Everything is installed."}</p> : null}
      </div>
    </section>
  );
}
