// Gallery of every experience widget (web/experiences-gallery.html), for screenshots and design review.
import { createRoot } from "react-dom/client";
import { ExperienceView } from "./Experience";
import type { ExperienceData } from "./types";
import "../styles/hub.css";
import "../styles/app.css";

const examples: ExperienceData[] = [
  { kind: "chord-explorer", ask: "Switch between major and minor. What changes?", spec: { root: "C", qualities: ["major", "minor", "diminished", "augmented"] } },
  { kind: "instrument", ask: "Play the C major scale.", spec: { octaves: 2, start: "C4", highlight: ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"] } },
  { kind: "ear-trainer", ask: "Name the interval you hear.", spec: { mode: "interval", items: ["minor 3rd", "major 3rd", "perfect 5th"], rounds: 5 } },
  { kind: "metronome", ask: "Clap along in 3/4.", spec: { bpm: 90, beats: 3 } },
  { kind: "predict-reveal", ask: "Predict first.", spec: { question: "A red blood cell is placed in pure water. What happens?", options: ["It shrinks", "It swells and may burst", "Nothing"], correct: 1, reveal: "Water moves **into** the cell by osmosis, towards the higher solute concentration, so it swells and can burst (haemolysis)." } },
  { kind: "sort", ask: "Sort each organelle by cell type.", spec: { buckets: ["Plant only", "Both"], items: [{ text: "Chloroplast", bucket: "Plant only" }, { text: "Nucleus", bucket: "Both" }, { text: "Cell wall", bucket: "Plant only" }, { text: "Mitochondrion", bucket: "Both" }] } },
  { kind: "order", ask: "Put the blood flow in order.", spec: { items: ["Right atrium", "Right ventricle", "Lungs", "Left atrium", "Left ventricle", "Aorta"] } },
  { kind: "match", ask: "Match each term.", spec: { pairs: [{ left: "Mitosis", right: "Division into two identical cells" }, { left: "Meiosis", right: "Division into four sex cells" }, { left: "Osmosis", right: "Water moving across a membrane" }] } },
  { kind: "process-stepper", ask: "Walk through one heartbeat.", spec: { steps: [{ title: "Atria fill", text: "Blood returns to the atria from the veins." }, { title: "Atria contract", text: "Blood is pushed into the ventricles." }, { title: "Ventricles contract", text: "Valves snap shut; blood leaves through the arteries." }, { title: "Relax", text: "The heart relaxes and fills again." }] } },
  { kind: "labelled-image", ask: "Tap each part.", spec: { src: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 240"><rect width="400" height="240" fill="#fff"/><ellipse cx="200" cy="120" rx="170" ry="95" fill="#e9f5e1" stroke="#6a9" stroke-width="4"/><circle cx="190" cy="115" r="38" fill="#cfe0f7" stroke="#58a" stroke-width="3"/><ellipse cx="290" cy="80" rx="26" ry="12" fill="#f7d7c4" stroke="#c86"/></svg>'), alt: "A simple cell", credit: "Diagram: Learn Anything (generated)", mode: "explore", labels: [{ x: 47, y: 48, text: "Nucleus", detail: "Holds the DNA." }, { x: 72, y: 33, text: "Mitochondrion", detail: "Releases energy in respiration." }, { x: 12, y: 50, text: "Cell membrane", detail: "Controls what goes in and out." }] } },
  { kind: "instrument", ask: "Play the chords C, G, Am, F.", spec: { octaves: 2, start: "C4", highlight: [], sequence: [{ label: "C", notes: ["C4", "E4", "G4"] }, { label: "G", notes: ["G4", "B4", "D5"] }, { label: "Am", notes: ["A4", "C5", "E5"] }, { label: "F", notes: ["F4", "A4", "C5"] }] } },
  { kind: "play-back", ask: "Play the chords C, G, Am, F, then check it.", spec: { prompt: "Strum each chord once and let it ring.", tempo: 70, expected: [{ label: "C", notes: ["C4", "E4", "G4"] }, { label: "G", notes: ["G4", "B4", "D5"] }, { label: "Am", notes: ["A4", "C5", "E5"] }, { label: "F", notes: ["F4", "A4", "C5"] }] } },
  { kind: "show-work", ask: "Sketch a sphere lit from the top left.", spec: { brief: "Draw a sphere with a light source at the top left.", criteria: ["The light side faces top left", "The shadow is on the opposite side", "It looks round, not flat"], mode: "both", subject: "drawing" } },
  { kind: "function-explorer", ask: "What do a and b do to the wave?", spec: { expr: "a*sin(b*x)", params: [{ name: "a", min: 0, max: 3, value: 1, step: 0.1 }, { name: "b", min: 0.2, max: 4, value: 1, step: 0.1 }], xmin: -6.3, xmax: 6.3 } },
  { kind: "fretboard", ask: "Pluck the C major chord shape.", spec: { instrument: "guitar", frets: 12, highlight: ["C", "E", "G"], shape: "C", labels: true } },
  { kind: "note-map", ask: "Play the notes and see them three ways.", spec: { notes: ["C4", "E4", "G4"], show: ["staff", "piano", "guitar"] } },
  { kind: "rhythm-grid", ask: "Make a beat you could dance to.", spec: { steps: 16, bpm: 100, tracks: [{ name: "kick", pattern: "x...x...x...x..." }, { name: "snare", pattern: "....x.......x..." }, { name: "hat", pattern: "x.x.x.x.x.x.x.x." }] } },
  { kind: "sound-lab", ask: "Add harmonics. How does the sound change?", spec: { freq: 220, harmonics: [1, 0.5, 0.3, 0, 0, 0] } },
  { kind: "anatomy", ask: "Tap each part of the heart.", spec: { art: "heart", mode: "explore", animate: true } },
  { kind: "anatomy", ask: "Name the highlighted part.", spec: { art: "neuron", mode: "quiz", animate: true } },
  { kind: "shape-lab", ask: "Drag the corners to make an area of 12.", spec: { sides: 3, show: ["sides", "angles", "area"], goal: { measure: "area", value: 12 } } },
  { kind: "projectile", ask: "Hit the target.", spec: { gravity: 9.8, targetX: 30, targetR: 2, maxSpeed: 30 } },
  { kind: "dice-lab", ask: "Roll 500 times. What shape appears?", spec: { mode: "dice", count: 2 } },
  { kind: "bit-flipper", ask: "Make the number 13.", spec: { bits: 8, target: 13 } },
  { kind: "sort-visualiser", ask: "Which one finishes in fewer steps?", spec: { algorithms: ["bubble", "insertion", "quick"], size: 14 } },
  { kind: "pathfinder", ask: "Compare how the two searches explore.", spec: { rows: 9, cols: 14, walls: [[3, 5], [4, 5], [5, 5]], start: [4, 1], goal: [4, 12], algorithms: ["bfs", "astar"] } },
  { kind: "colour-lab", ask: "Find a colour that harmonises.", spec: { hue: 210, sat: 70, light: 50, scheme: "complementary" } },
  { kind: "paint-canvas", ask: "Paint a sky with a thirds guide.", spec: { palette: ["#c0392b", "#e6a817", "#3b78d8"], brush: "watercolour", guide: "thirds", prompt: "paint a sky" } },
  { kind: "sketch-scene", ask: "Watch it draw itself.", spec: { style: "watercolour", paper: "#f6f0e2", title: "Sunrise", items: [{ shape: "circle", x: 50, y: 40, w: 20, h: 20, colour: "#e6a817", label: "Sun" }, { shape: "rect", x: 50, y: 85, w: 100, h: 30, colour: "#3b78d8", label: "Sea" }] } },
];

createRoot(document.getElementById("root")!).render(
  <main style={{ maxWidth: 720, margin: "24px auto", padding: "0 16px" }}>
    {examples.map((e, i) => <ExperienceView key={i} e={e} />)}
  </main>,
);
