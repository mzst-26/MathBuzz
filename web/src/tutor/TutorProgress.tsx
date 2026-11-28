// Live progress of a tutor turn before the first token: the current stage, the model and where it runs, seconds elapsed.
import { useEffect, useState } from "react";
import "./progress.css";

export interface Progress { stage: string; model?: string; device?: string }

export function TutorProgress({ progress, now = () => Date.now() }: { progress: Progress; now?: () => number }) {
  const [start] = useState(now);
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setSecs(Math.max(0, Math.floor((now() - start) / 1000))), 1000);
    return () => clearInterval(t);
  }, [start, now]);
  const caption = [progress.model, progress.device ? `on ${progress.device}` : "", `${secs}s`].filter(Boolean).join(" · ");
  return (
    <div className="tt-progress">
      <span className="tt-pulse" aria-hidden="true" />
      <span className="tt-pline" aria-live="polite">{progress.stage}</span>
      <span className="tt-pcap small mute">{caption}</span>
    </div>
  );
}
