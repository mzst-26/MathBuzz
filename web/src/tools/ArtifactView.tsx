// Shows what a tool made: a picture (PNG or SVG), a video (MP4), a 3D model (GLB, lazy three.js viewer) and, for
// SymPy and Octave, the worked result. Takes a stored visual block or the artefact of a finished job.
import katex from "katex";
import { lazy, Suspense } from "react";
import { artifactUrl, posterFile, primaryFile, viewKind, type Artifact, type ArtifactBlock } from "./api";
import { isBrowserDoc } from "./renderers/types";
import "./tools.css";

const GlbViewer = lazy(() => import("./GlbViewer"));
const BrowserArtifact = lazy(() => import("./renderers/BrowserArtifact").then((m) => ({ default: m.BrowserArtifact })));

interface Props {
  block?: ArtifactBlock;
  artifact?: Artifact;
  tool?: string;
  template?: string;
  caption?: string;
}

// LaTeX from a tool as HTML; KaTeX escapes the text, and a bad formula is shown as plain text
function TeX({ tex }: { tex: string }) {
  const html = katex.renderToString(tex, { throwOnError: false, output: "html", strict: "ignore", trust: false });
  return <span className="la-art-tex" dangerouslySetInnerHTML={{ __html: html }} />;
}

interface Step {
  text?: string;
  rule?: string;
  latex?: string;
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : "";
}

// The verdict of a SymPy check in words
function verdict(equal: unknown): string {
  if (equal === true) {
    return "Equal: the step is correct.";
  }
  if (equal === false) {
    return "Not equal: the step changes the value.";
  }
  return "Could not decide.";
}

// The colour class of a verdict
function verdictClass(equal: unknown): string {
  if (equal === true) {
    return "ok";
  }
  if (equal === false) {
    return "no";
  }
  return "";
}

// The worked part of a result: verdict, steps, answers and printed output
export function ResultView({ result }: { result: Record<string, unknown> }) {
  const steps = Array.isArray(result.steps) ? (result.steps as Step[]) : [];
  const solutions = Array.isArray(result.solutions) ? (result.solutions as unknown[]).map(asText) : [];
  const answer = asText(result.result) || asText(result.value) || asText(result.line) || asText(result.series);
  const output = asText(result.output);
  const counterexample = result.counterexample as Record<string, unknown> | null | undefined;
  return (
    <div className="la-art-result">
      {"equal" in result ? (
        <p className={`la-art-verdict ${verdictClass(result.equal)}`}>
          {verdict(result.equal)} <span className="mute">{asText(result.method)}</span>
        </p>
      ) : null}
      {counterexample ? (
        <p className="small mute">Counterexample: {JSON.stringify(counterexample)}</p>
      ) : null}
      {steps.length > 0 ? (
        <ol className="la-art-steps">
          {steps.map((step, i) => (
            <li key={i}>
              <span>{step.text ?? step.rule ?? ""}</span>
              {step.latex ? <TeX tex={step.latex} /> : null}
            </li>
          ))}
        </ol>
      ) : null}
      {solutions.length > 0 ? (
        <p>
          Solutions:{" "}
          {solutions.map((tex, i) => (
            <span key={i} className="la-art-sol"><TeX tex={tex} /></span>
          ))}
        </p>
      ) : null}
      {answer ? <p>Result: <TeX tex={answer} /></p> : null}
      {output ? <pre className="la-art-output">{output}</pre> : null}
    </div>
  );
}

export function ArtifactView({ block, artifact, tool, template, caption }: Props) {
  const hash = block?.artifact.hash ?? artifact?.hash ?? "";
  const files = block?.artifact.files ?? artifact?.files.map((f) => f.name) ?? [];
  const toolName = block?.tool ?? tool ?? "tool";
  const templateName = block?.template ?? template ?? "";
  const label = caption ?? `${templateName || toolName} made with ${toolName}`;
  const main = primaryFile(files);
  const mainUrl = main ? artifactUrl(hash, main) : "";
  const poster = posterFile(files);
  const posterUrl = poster ? artifactUrl(hash, poster) : "";
  const kind = main ? viewKind(main) : "none";
  const downloads = files.filter((f) => artifactUrl(hash, f) !== "");
  // a browser tool stores spec.json, drawn in the page by its renderer
  const browserDoc = artifact?.result && isBrowserDoc(artifact.result) ? artifact.result : null;
  const specUrl = !browserDoc && files.includes("spec.json") ? artifactUrl(hash, "spec.json") : "";
  if (browserDoc || specUrl) {
    return (
      <figure className="la-art" data-tool={toolName} data-kind="browser">
        <Suspense fallback={<p className="mute">Loading figure…</p>}>
          <BrowserArtifact doc={browserDoc} url={specUrl || undefined} />
        </Suspense>
        <figcaption className="la-art-caption">
          <span>{caption ?? `${toolName}${templateName ? " · " + templateName : ""}`}</span>
        </figcaption>
      </figure>
    );
  }

  return (
    <figure className="la-art" data-tool={toolName} data-kind={kind}>
      {kind === "image" && mainUrl ? <img className="la-art-img" src={mainUrl} alt={label} loading="lazy" /> : null}
      {kind === "video" && mainUrl ? (
        <video className="la-art-video" src={mainUrl} controls preload="metadata" aria-label={label} />
      ) : null}
      {kind === "model" && mainUrl ? (
        <Suspense fallback={posterUrl ? <img className="la-art-img" src={posterUrl} alt={label} /> : null}>
          <GlbViewer url={mainUrl} poster={posterUrl || undefined} label={label} />
        </Suspense>
      ) : null}
      {artifact?.result ? <ResultView result={artifact.result} /> : null}
      <figcaption className="la-art-caption">
        <span>{caption ?? `${toolName}${templateName ? " · " + templateName : ""}`}</span>
        {downloads.length > 0 ? (
          <span className="la-art-files">
            {downloads.map((f) => (
              <a key={f} href={artifactUrl(hash, f)} download={f}>{f}</a>
            ))}
          </span>
        ) : null}
      </figcaption>
    </figure>
  );
}
