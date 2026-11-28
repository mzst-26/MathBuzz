// The lazy 3D viewer: three.js and the model load only when this component is shown. Until the model is ready,
// and if WebGL or the model fails, the still picture (poster) is shown instead.
import { useEffect, useRef, useState } from "react";
import { apiToken } from "../lib/api";
import { buildScene, parseGlb } from "./glb";
import { mountViewer } from "./viewer3d";

interface Props {
  url: string;
  poster?: string;
  label: string;
}

type State = "loading" | "ready" | "error";

export default function GlbViewer({ url, poster, label }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<State>("loading");
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let stopped = false;
    let cleanup = () => {};
    setState("loading");
    const load = async () => {
      const T = await import("../kit/vendor/three/three.min.mjs");
      const response = await fetch(url, { headers: { "x-la-token": apiToken() } });
      if (!response.ok) {
        throw new Error(`The model could not be loaded (${response.status}).`);
      }
      const parsed = parseGlb(await response.arrayBuffer());
      if (stopped || !host.current) {
        return;
      }
      const model = buildScene(T, parsed);
      cleanup = mountViewer(T, host.current, model);
      setState("ready");
    };
    load().catch((error: unknown) => {
      if (!stopped) {
        setProblem(error instanceof Error ? error.message : "The model could not be shown.");
        setState("error");
      }
    });
    return () => {
      stopped = true;
      cleanup();
    };
  }, [url]);

  return (
    <div className="la-art-3d" data-state={state}>
      <div ref={host} className="la-art-3d-host" aria-label={label} />
      {state !== "ready" && poster ? <img className="la-art-poster" src={poster} alt={label} /> : null}
      {state === "loading" ? <p className="la-art-note">Loading the 3D model…</p> : null}
      {state === "error" ? <p className="la-art-note">{problem} The picture is shown instead.</p> : null}
      {state === "ready" ? <p className="la-art-note">Drag to turn, scroll to zoom, or use the arrow keys.</p> : null}
    </div>
  );
}
