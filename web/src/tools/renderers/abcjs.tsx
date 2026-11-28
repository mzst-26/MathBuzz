// Music renderer: abcMusic.ts writes the ABC text from enum values and note tokens, abcjs engraves it as SVG, and
// synth.ts plays it. Answers of ear training and quizzes stay hidden until the student reveals them.
import { useEffect, useRef, useState } from "react";
import { intervalItems, keySignatureScores, midiOf, scoreFor, type NoteEvent, type Score } from "./abcMusic";
import { playEvents } from "./synth";
import { textOf, type RendererProps } from "./types";

type Abc = typeof import("abcjs");
let abcModule: Promise<Abc> | null = null;

function loadAbc(): Promise<Abc> {
  if (!abcModule) {
    abcModule = import("abcjs").then((m) => ((m as unknown as { default?: Abc }).default ?? m) as Abc);
  }
  return abcModule;
}

// Engraves one ABC text into a div; the text is ours, abcjs draws it as SVG
function Stave({ abc, label, small = false }: { abc: string; label: string; small?: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let live = true;
    loadAbc()
      .then((lib) => {
        if (live && host.current) {
          //a near empty key signature stave would be scaled to a sliver by responsive resize
          const sizing = small ? { staffwidth: 110, scale: 1 } : { responsive: "resize" as const };
          lib.renderAbc(host.current, abc, { ...sizing, add_classes: true, paddingtop: 4, paddingbottom: 4 });
        }
      })
      .catch(() => live && setError(true));
    return () => {
      live = false;
    };
  }, [abc, small]);
  return (
    <>
      <div ref={host} className="la-br-stave" role="img" aria-label={label} />
      {error ? <p className="la-br-error" role="alert">The music could not be drawn.</p> : null}
    </>
  );
}

// A play and stop button for a list of events
function PlayButton({ events, tempo, label = "Play" }: { events: NoteEvent[]; tempo: number; label?: string }) {
  const [playing, setPlaying] = useState(false);
  const stopRef = useRef<() => void>(() => undefined);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => {
    stopRef.current();
    window.clearTimeout(timer.current);
  }, []);
  const toggle = () => {
    if (playing) {
      stopRef.current();
      window.clearTimeout(timer.current);
      setPlaying(false);
      return;
    }
    const run = playEvents(events, tempo);
    stopRef.current = run.stop;
    setPlaying(true);
    timer.current = window.setTimeout(() => setPlaying(false), run.seconds * 1000 + 200);
  };
  return (
    <button type="button" className="la-br-btn" onClick={toggle} aria-pressed={playing}>
      {playing ? "Stop" : label}
    </button>
  );
}

function Reveal({ shown, onShow }: { shown: boolean; onShow: () => void }) {
  return shown ? null : <button type="button" className="la-br-btn" onClick={onShow}>Reveal</button>;
}

// Ear training: one play button per interval, the score with names after Reveal
function EarTraining({ spec, score }: { spec: Record<string, unknown>; score: Score }) {
  const [shown, setShown] = useState(false);
  const items = intervalItems(spec);
  const tempo = score.tempo;
  return (
    <div className="la-br-music">
      <p className="small mute">Play each interval, write down its name, then reveal the answers.</p>
      <div className="la-br-row">
        {items.map((item, i) => {
          const midi = item.pitches.map(midiOf);
          const events: NoteEvent[] = spec.harmonic === true
            ? [{ midi, start: 0, length: 2 }]
            : [{ midi: [midi[0]], start: 0, length: 1 }, { midi: [midi[1]], start: 1, length: 1 }];
          return <PlayButton key={i} events={events} tempo={tempo} label={`Play ${i + 1}`} />;
        })}
        <Reveal shown={shown} onShow={() => setShown(true)} />
      </div>
      {shown ? <Stave abc={score.abc} label="Intervals with their names" /> : null}
    </div>
  );
}

export default function AbcView({ spec, template }: RendererProps) {
  const kind = textOf(spec.kind);
  const hidden = spec.hidden === true || (kind === "clefReading" && spec.hideNames === true) || (kind === "keySignatures" && spec.hideNames === true);
  const [shown, setShown] = useState(!hidden);

  if (kind === "keySignatures") {
    const staves = keySignatureScores(spec);
    return (
      <div className="la-br-music">
        <div className="la-br-keys">
          {staves.map((s, i) => (
            <figure key={s.key + i} className="la-br-key">
              <Stave abc={s.abc} small label={shown ? s.name : `Key signature ${i + 1}`} />
              <figcaption>{shown ? s.name : `${i + 1}. ?`}</figcaption>
            </figure>
          ))}
        </div>
        <Reveal shown={shown} onShow={() => setShown(true)} />
      </div>
    );
  }

  const score = scoreFor(spec);
  if (!score) {
    return <p className="la-br-error" role="alert">Unknown music template.</p>;
  }
  if (kind === "intervals" && spec.hidden === true) {
    return <EarTraining spec={spec} score={score} />;
  }
  const visible = kind === "clefReading" ? scoreFor({ ...spec, hideNames: !shown }) ?? score : score;
  const caption = textOf(spec.caption);
  const label = `${template} score`;
  return (
    <div className="la-br-music">
      {kind === "melody" && hidden && !shown ? (
        <p className="small mute">Listen, write the melody down, then reveal it.</p>
      ) : (
        <Stave abc={visible.abc} label={label} />
      )}
      {caption ? <p className="la-br-caption">{caption}</p> : null}
      <div className="la-br-row">
        {kind !== "clefReading" ? <PlayButton events={score.events} tempo={score.tempo} /> : null}
        {hidden ? <Reveal shown={shown} onShow={() => setShown(true)} /> : null}
      </div>
    </div>
  );
}
