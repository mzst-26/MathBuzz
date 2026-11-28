// The host of an interactive experience block: a quiet card with the one-line ask and the widget.
// Widgets load on demand; an unknown kind shows nothing (the page still reads fine without it).
import { lazy, Suspense, useContext, useRef, type ComponentType } from "react";
import { engagementApi } from "../engagement/api";
import { FeedbackSpace } from "../kit/Feedback";
import { ACTIVE_KINDS, BlockDoneContext } from "../unit/activity";
import type { ExperienceData, Report, WidgetProps } from "./types";
import "./experiences.css";

type AnyWidget = ComponentType<WidgetProps<never>>;
const music = () => import("./MusicWidgets");
const practice = () => import("./PracticeWidgets");
const music2 = () => import("./MusicWidgets2");
const maths = () => import("./MathLabs");
const algo = () => import("./AlgoLabs");
const art = () => import("./ArtWidgets");
const playback = () => import("./PlayBack");
const showwork = () => import("./ShowWork");

const WIDGETS: Record<string, { label: string; load: () => Promise<{ default: AnyWidget }> }> = {
  instrument: { label: "Play", load: () => music().then((m) => ({ default: m.Instrument as AnyWidget })) },
  "chord-explorer": { label: "Listen", load: () => music().then((m) => ({ default: m.ChordExplorer as AnyWidget })) },
  "ear-trainer": { label: "Ear", load: () => music().then((m) => ({ default: m.EarTrainer as AnyWidget })) },
  metronome: { label: "Tempo", load: () => music().then((m) => ({ default: m.Metronome as AnyWidget })) },
  "predict-reveal": { label: "Predict", load: () => practice().then((m) => ({ default: m.PredictReveal as AnyWidget })) },
  sort: { label: "Sort", load: () => practice().then((m) => ({ default: m.SortItems as AnyWidget })) },
  order: { label: "Order", load: () => practice().then((m) => ({ default: m.OrderItems as AnyWidget })) },
  match: { label: "Match", load: () => practice().then((m) => ({ default: m.MatchPairs as AnyWidget })) },
  "process-stepper": { label: "Steps", load: () => practice().then((m) => ({ default: m.ProcessStepper as AnyWidget })) },
  "labelled-image": { label: "Explore", load: () => practice().then((m) => ({ default: m.LabelledImage as AnyWidget })) },
  "play-back": { label: "Play it back", load: () => playback().then((m) => ({ default: m.PlayBack as AnyWidget })) },
  "show-work": { label: "Show your work", load: () => showwork().then((m) => ({ default: m.ShowWork as AnyWidget })) },
  fretboard: { label: "Fretboard", load: () => music2().then((m) => ({ default: m.Fretboard as AnyWidget })) },
  "note-map": { label: "See and hear", load: () => music2().then((m) => ({ default: m.NoteMap as AnyWidget })) },
  "rhythm-grid": { label: "Rhythm", load: () => music2().then((m) => ({ default: m.RhythmGrid as AnyWidget })) },
  "sound-lab": { label: "Sound lab", load: () => music2().then((m) => ({ default: m.SoundLab as AnyWidget })) },
  anatomy: { label: "Look inside", load: () => import("./AnatomyWidget").then((m) => ({ default: m.Anatomy as AnyWidget })) },
  "shape-lab": { label: "Shapes", load: () => maths().then((m) => ({ default: m.ShapeLab as AnyWidget })) },
  projectile: { label: "Game", load: () => maths().then((m) => ({ default: m.Projectile as AnyWidget })) },
  "dice-lab": { label: "Chance", load: () => maths().then((m) => ({ default: m.DiceLab as AnyWidget })) },
  "bit-flipper": { label: "Bits", load: () => maths().then((m) => ({ default: m.BitFlipper as AnyWidget })) },
  "sort-visualiser": { label: "Watch it run", load: () => algo().then((m) => ({ default: m.SortVisualiser as AnyWidget })) },
  pathfinder: { label: "Watch it run", load: () => algo().then((m) => ({ default: m.Pathfinder as AnyWidget })) },
  "colour-lab": { label: "Colour", load: () => art().then((m) => ({ default: m.ColourLab as AnyWidget })) },
  "paint-canvas": { label: "Paint", load: () => art().then((m) => ({ default: m.PaintCanvas as AnyWidget })) },
  "sketch-scene": { label: "Sketch", load: () => art().then((m) => ({ default: m.SketchScene as AnyWidget })) },
  "function-explorer": { label: "Explore", load: () => import("./FunctionExplorer").then((m) => ({ default: m.FunctionExplorer as AnyWidget })) },
};

const lazyCache: Record<string, AnyWidget> = {};
function widgetFor(kind: string): AnyWidget | null {
  const w = WIDGETS[kind];
  if (!w) return null;
  lazyCache[kind] ??= lazy(w.load) as unknown as AnyWidget;
  return lazyCache[kind];
}

export const experienceKinds = Object.keys(WIDGETS);

export function ExperienceView({ e }: { e: ExperienceData }) {
  const space = useContext(FeedbackSpace);
  const blockDone = useContext(BlockDoneContext);
  const started = useRef(Date.now());
  const Widget = widgetFor(e.kind);
  if (!Widget) return null;
  const report = (r: Report) => {
    if (ACTIVE_KINDS.includes(e.kind)) blockDone?.();
    if (!space) return;
    const payload: Record<string, string | number | boolean> = { kind: e.kind, action: r.action, timeMs: Date.now() - started.current };
    if (r.correct !== undefined) payload.correct = r.correct;
    if (r.score !== undefined) payload.score = r.score;
    engagementApi.event(space, "experience", payload).catch(() => undefined);
  };
  return (
    <section className="xp" data-kind={e.kind} aria-label={e.ask || WIDGETS[e.kind].label}>
      <header className="xp-h"><span className="xp-tag">{WIDGETS[e.kind].label}</span>{e.ask ? <p>{e.ask}</p> : null}</header>
      <Suspense fallback={<div className="xp-wait" aria-busy="true" />}>
        <Widget spec={e.spec as never} report={report} />
      </Suspense>
    </section>
  );
}
