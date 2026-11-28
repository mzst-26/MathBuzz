// Shows the artefact of a browser tool: loads its renderer lazily and draws the stored, validated spec.
import { Component, lazy, Suspense, useEffect, useMemo, useState, type ComponentType, type ReactNode } from "react";
import { rendererLoaders } from "./loaders";
import { isBrowserDoc, textOf, type BrowserDoc, type RendererProps } from "./types";
import "./renderers.css";

interface Props {
  // The spec document, when the job result is already here
  doc?: BrowserDoc | null;
  // Or the URL of spec.json, for a stored visual block
  url?: string;
}

// A renderer crash shows a message instead of breaking the page
class Guard extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return <p className="la-br-error" role="alert">This interactive figure could not be drawn.</p>;
    }
    return this.props.children;
  }
}

const cache: Record<string, ComponentType<RendererProps>> = {};

// The lazy component of a renderer id, made once
function lazyRenderer(id: string): ComponentType<RendererProps> | null {
  const loader = rendererLoaders[id];
  if (!loader) {
    return null;
  }
  if (!cache[id]) {
    cache[id] = lazy(loader);
  }
  return cache[id];
}

export function BrowserArtifact({ doc, url }: Props) {
  const [loaded, setLoaded] = useState<BrowserDoc | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (doc || !url) {
      return;
    }
    let live = true;
    fetch(url, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data: unknown) => {
        if (!live) {
          return;
        }
        if (isBrowserDoc(data)) {
          setLoaded(data);
        } else {
          setError("The figure data is not valid.");
        }
      })
      .catch(() => live && setError("The figure data could not be loaded."));
    return () => {
      live = false;
    };
  }, [doc, url]);

  const current = doc ?? loaded;
  const Renderer = useMemo(() => (current ? lazyRenderer(current.renderer) : null), [current]);
  if (error) {
    return <p className="la-br-error" role="alert">{error}</p>;
  }
  if (!current) {
    return <p className="la-br-wait mute">Loading figure…</p>;
  }
  if (!Renderer) {
    return <p className="la-br-error" role="alert">Unknown figure type {current.renderer}.</p>;
  }
  const title = textOf(current.spec.title);
  return (
    <div className="la-br" data-renderer={current.renderer} data-template={current.template}>
      {title ? <p className="la-br-title">{title}</p> : null}
      <Guard>
        <Suspense fallback={<p className="la-br-wait mute">Loading {current.renderer}…</p>}>
          <Renderer spec={current.spec} template={current.template} />
        </Suspense>
      </Guard>
    </div>
  );
}
