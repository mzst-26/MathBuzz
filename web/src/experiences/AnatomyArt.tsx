// Built-in illustrations for the anatomy widget: soft flat drawings with labelled parts (x, y in a 400 x 300 box).
// They are drawn here, so they work offline and need no licence. Animated parts use the classes in experiences.css.
import type { ReactElement } from "react";

export interface Part { name: string; detail: string; x: number; y: number }
export interface Art { title: string; svg: ReactElement; parts: Part[] }

const ART: Record<string, Art> = {
  heart: {
    title: "The heart",
    parts: [
      { name: "Right atrium", detail: "Receives oxygen-poor blood from the body through the vena cava.", x: 34, y: 38 },
      { name: "Right ventricle", detail: "Pumps blood to the lungs through the pulmonary artery.", x: 40, y: 70 },
      { name: "Left atrium", detail: "Receives oxygen-rich blood back from the lungs.", x: 68, y: 38 },
      { name: "Left ventricle", detail: "The strongest chamber: pumps blood round the whole body through the aorta.", x: 62, y: 70 },
      { name: "Aorta", detail: "The largest artery. It carries oxygen-rich blood to the body.", x: 70, y: 10 },
      { name: "Vena cava", detail: "The large vein bringing oxygen-poor blood from the body.", x: 22, y: 22 },
      { name: "Pulmonary artery", detail: "Takes oxygen-poor blood to the lungs.", x: 46, y: 12 },
    ],
    svg: (
      <g className="xp-beat">
        <path d="M200 70C140 40 70 80 80 150c10 70 90 110 120 130 30-20 110-60 120-130 10-70-60-110-120-80z" fill="#e8a1a1" stroke="#8c2f39" strokeWidth="3" />
        <path d="M120 140c-10 60 40 105 80 122V140z" fill="#7aa7d9" stroke="#8c2f39" strokeWidth="2" />
        <path d="M200 140v122c50-17 100-62 90-122z" fill="#e0525e" stroke="#8c2f39" strokeWidth="2" />
        <ellipse cx="135" cy="105" rx="40" ry="32" fill="#9cc0e6" stroke="#8c2f39" strokeWidth="2" />
        <ellipse cx="275" cy="105" rx="40" ry="32" fill="#ee6b76" stroke="#8c2f39" strokeWidth="2" />
        <path d="M215 82C212 25 275 8 288 52v30" fill="none" stroke="#c63b49" strokeWidth="22" strokeLinecap="round" />
        <path d="M185 80c-8-40-38-52-70-40" fill="none" stroke="#5b8fcb" strokeWidth="18" strokeLinecap="round" />
        <path d="M110 95V30" fill="none" stroke="#5b8fcb" strokeWidth="20" strokeLinecap="round" />
        <path className="xp-flow" d="M110 90V35M185 78c-8-38-38-50-68-38M215 80c-3-50 55-62 73-28" fill="none" stroke="#fff" strokeWidth="3" strokeDasharray="4 12" />
      </g>
    ),
  },
  "animal-cell": {
    title: "An animal cell",
    parts: [
      { name: "Cell membrane", detail: "A thin, flexible boundary that controls what enters and leaves.", x: 10, y: 50 },
      { name: "Nucleus", detail: "Holds the DNA and directs the cell.", x: 46, y: 48 },
      { name: "Mitochondrion", detail: "Releases energy from glucose in respiration.", x: 76, y: 32 },
      { name: "Endoplasmic reticulum", detail: "Folded membranes that make and carry proteins and lipids.", x: 30, y: 74 },
      { name: "Golgi apparatus", detail: "Packages proteins into vesicles for delivery.", x: 72, y: 72 },
      { name: "Ribosome", detail: "Tiny machines that build proteins.", x: 22, y: 28 },
      { name: "Lysosome", detail: "Contains enzymes that break down waste.", x: 58, y: 84 },
    ],
    svg: (
      <g>
        <ellipse cx="200" cy="150" rx="185" ry="135" fill="#f6e3d4" stroke="#c98b6b" strokeWidth="5" />
        <circle cx="185" cy="145" r="52" fill="#cdd9f2" stroke="#6f86bf" strokeWidth="3" /><circle cx="175" cy="138" r="15" fill="#8a9bd0" />
        <g fill="#f4b07a" stroke="#c4682c" strokeWidth="2.5">
          <ellipse cx="305" cy="95" rx="30" ry="15" transform="rotate(-25 305 95)" /><ellipse cx="320" cy="200" rx="26" ry="13" transform="rotate(30 320 200)" /><ellipse cx="100" cy="215" rx="24" ry="12" transform="rotate(-10 100 215)" />
        </g>
        <path d="M95 190c20-14 30 14 50 0s30 14 50 0M95 208c20-14 30 14 50 0s30 14 50 0" fill="none" stroke="#7fb59a" strokeWidth="5" strokeLinecap="round" />
        <g fill="none" stroke="#d9a441" strokeWidth="6" strokeLinecap="round"><path d="M270 225c25-8 55-8 75 4" /><path d="M275 240c25-8 52-8 68 3" /><path d="M280 255c20-6 40-6 55 2" /></g>
        <g fill="#6f6f6f"><circle cx="90" cy="85" r="4" /><circle cx="105" cy="100" r="4" /><circle cx="120" cy="80" r="4" /><circle cx="78" cy="110" r="4" /></g>
        <circle cx="235" cy="255" r="14" fill="#c9a0dc" stroke="#7d4f93" strokeWidth="2.5" />
      </g>
    ),
  },
  "plant-cell": {
    title: "A plant cell",
    parts: [
      { name: "Cell wall", detail: "A rigid layer of cellulose that supports and shapes the cell.", x: 6, y: 50 },
      { name: "Large vacuole", detail: "Stores water and sap and keeps the cell firm.", x: 55, y: 55 },
      { name: "Chloroplast", detail: "Where photosynthesis happens: light, water and carbon dioxide make glucose.", x: 20, y: 25 },
      { name: "Nucleus", detail: "Holds the DNA and directs the cell.", x: 78, y: 28 },
      { name: "Mitochondrion", detail: "Releases energy in respiration.", x: 80, y: 78 },
      { name: "Cell membrane", detail: "Just inside the wall; controls what passes in and out.", x: 94, y: 50 },
    ],
    svg: (
      <g>
        <rect x="20" y="20" width="360" height="260" rx="28" fill="#dfeccb" stroke="#4f7d33" strokeWidth="9" />
        <rect x="32" y="32" width="336" height="236" rx="20" fill="#eef6df" stroke="#8cb468" strokeWidth="3" />
        <ellipse cx="215" cy="165" rx="105" ry="85" fill="#cfe6f2" stroke="#6aa5c4" strokeWidth="3" />
        <g fill="#6dbb4f" stroke="#3a7d2a" strokeWidth="2.5"><ellipse cx="80" cy="75" rx="28" ry="15" /><ellipse cx="90" cy="190" rx="26" ry="14" transform="rotate(20 90 190)" /><ellipse cx="130" cy="125" rx="22" ry="12" transform="rotate(-30 130 125)" /></g>
        <circle cx="312" cy="85" r="36" fill="#cdd9f2" stroke="#6f86bf" strokeWidth="3" /><circle cx="305" cy="80" r="11" fill="#8a9bd0" />
        <ellipse cx="320" cy="232" rx="22" ry="11" fill="#f4b07a" stroke="#c4682c" strokeWidth="2.5" />
      </g>
    ),
  },
  neuron: {
    title: "A neuron",
    parts: [
      { name: "Dendrites", detail: "Branches that receive signals from other neurons.", x: 14, y: 34 },
      { name: "Cell body", detail: "Contains the nucleus and keeps the neuron alive.", x: 30, y: 52 },
      { name: "Axon", detail: "The long fibre that carries the electrical signal away.", x: 52, y: 52 },
      { name: "Myelin sheath", detail: "Fatty insulation that makes the signal travel faster.", x: 64, y: 40 },
      { name: "Axon terminals", detail: "Release chemicals (neurotransmitters) to pass the message on.", x: 92, y: 40 },
    ],
    svg: (
      <g>
        <g stroke="#7a5fa8" strokeWidth="5" strokeLinecap="round" fill="none"><path d="M95 130L45 80M95 140L30 140M95 150L45 205M70 110L55 60M45 80L20 70M45 80L35 55" /></g>
        <circle cx="120" cy="145" r="38" fill="#c9b8e8" stroke="#7a5fa8" strokeWidth="4" /><circle cx="120" cy="145" r="14" fill="#7a5fa8" />
        <path d="M158 145H330" stroke="#7a5fa8" strokeWidth="5" />
        {[0, 1, 2, 3, 4].map((i) => <rect key={i} x={178 + i * 30} y="132" width="24" height="26" rx="12" fill="#f3d9a6" stroke="#b08a3c" strokeWidth="2.5" />)}
        <g stroke="#7a5fa8" strokeWidth="4" strokeLinecap="round" fill="none"><path d="M330 145L372 105M330 145L376 145M330 145L372 190" /></g>
        <circle r="7" cy="145" fill="#ffb300" className="xp-pulse"><animate attributeName="cx" from="150" to="335" dur="2.2s" repeatCount="indefinite" /></circle>
      </g>
    ),
  },
  dna: {
    title: "DNA double helix",
    parts: [
      { name: "Sugar-phosphate backbone", detail: "The two outer strands that hold the molecule together.", x: 18, y: 14 },
      { name: "Adenine (A) pairs with thymine (T)", detail: "Two hydrogen bonds hold this pair.", x: 52, y: 30 },
      { name: "Guanine (G) pairs with cytosine (C)", detail: "Three hydrogen bonds hold this pair.", x: 52, y: 56 },
      { name: "Double helix", detail: "The twisted ladder shape, about 10 base pairs per turn.", x: 84, y: 76 },
    ],
    svg: (() => {
      const rungs: ReactElement[] = [];
      let a = "M", b = "M";
      for (let i = 0; i <= 60; i++) {
        const x = 40 + i * 5.2, p = (i / 60) * Math.PI * 4;
        const y1 = 150 + Math.sin(p) * 85, y2 = 150 - Math.sin(p) * 85;
        a += `${i ? "L" : ""}${x},${y1} `; b += `${i ? "L" : ""}${x},${y2} `;
        if (i % 4 === 0) rungs.push(<line key={i} x1={x} x2={x} y1={y1} y2={y2} stroke={i % 8 === 0 ? "#e0825e" : "#5fa8d3"} strokeWidth="5" strokeLinecap="round" opacity={0.35 + 0.65 * Math.abs(Math.cos(p))} />);
      }
      return <g><path d={a} fill="none" stroke="#7a5fa8" strokeWidth="7" strokeLinecap="round" /><path d={b} fill="none" stroke="#a95f8a" strokeWidth="7" strokeLinecap="round" />{rungs}</g>;
    })(),
  },
  lungs: {
    title: "The lungs",
    parts: [
      { name: "Trachea", detail: "The windpipe: air travels down it from the mouth and nose.", x: 50, y: 14 },
      { name: "Bronchi", detail: "Two tubes that branch from the trachea into each lung.", x: 50, y: 36 },
      { name: "Right lung (3 lobes)", detail: "Slightly larger than the left lung.", x: 26, y: 56 },
      { name: "Left lung (2 lobes)", detail: "Smaller, to leave room for the heart.", x: 74, y: 56 },
      { name: "Diaphragm", detail: "The muscle below the lungs that contracts to draw air in.", x: 50, y: 90 },
    ],
    svg: (
      <g>
        <g className="xp-breathe">
          <path d="M175 110C130 100 70 140 65 215c-3 40 25 50 60 40 35-8 50-40 50-80z" fill="#f2b6b6" stroke="#b04a55" strokeWidth="3" />
          <path d="M225 110c45-10 105 30 110 105 3 40-25 50-60 40-35-8-50-40-50-80z" fill="#f2b6b6" stroke="#b04a55" strokeWidth="3" />
          <path d="M100 170c25 10 50 8 70-5M105 215c25 8 45 5 65-8M230 168c22 12 50 10 72-4M232 213c22 8 45 6 65-6" fill="none" stroke="#b04a55" strokeWidth="2" opacity=".6" />
        </g>
        <path d="M200 20v90M200 110c-20 15-35 30-45 60M200 110c20 15 35 30 45 60" fill="none" stroke="#7aa7d9" strokeWidth="14" strokeLinecap="round" />
        <path d="M45 275c60-30 250-30 310 0" fill="none" stroke="#d9a441" strokeWidth="10" strokeLinecap="round" />
      </g>
    ),
  },
  eye: {
    title: "The eye",
    parts: [
      { name: "Cornea", detail: "The clear front window that does most of the focusing.", x: 14, y: 50 },
      { name: "Iris", detail: "The coloured muscle that changes the size of the pupil.", x: 30, y: 36 },
      { name: "Pupil", detail: "The opening that lets light in.", x: 24, y: 50 },
      { name: "Lens", detail: "Changes shape to focus light onto the retina.", x: 38, y: 50 },
      { name: "Retina", detail: "Light-sensitive layer of rods and cones at the back.", x: 82, y: 42 },
      { name: "Optic nerve", detail: "Carries the signals to the brain.", x: 94, y: 62 },
    ],
    svg: (
      <g>
        <circle cx="215" cy="150" r="115" fill="#f7f3ee" stroke="#8d7c6a" strokeWidth="4" />
        <path d="M322 105c18 20 18 70 0 90" fill="none" stroke="#c04b4b" strokeWidth="8" opacity=".75" />
        <path d="M100 100c-30 30-30 70 0 100 18-14 22-86 0-100z" fill="#dbeff7" stroke="#6aa5c4" strokeWidth="3" />
        <path d="M118 96v108" stroke="#5a7ea0" strokeWidth="14" strokeLinecap="round" /><ellipse cx="118" cy="150" rx="6" ry="30" fill="#1d1d1d" />
        <ellipse cx="150" cy="150" rx="22" ry="38" fill="#cfe9f5" stroke="#6aa5c4" strokeWidth="3" />
        <path d="M330 150h50" stroke="#c9a56a" strokeWidth="18" strokeLinecap="round" />
        <path className="xp-ray" d="M20 120l95 25M20 180l95-25" stroke="#ffb300" strokeWidth="3" strokeDasharray="6 8" />
      </g>
    ),
  },
  brain: {
    title: "The brain (side view)",
    parts: [
      { name: "Frontal lobe", detail: "Planning, decisions, speech and movement.", x: 28, y: 36 },
      { name: "Parietal lobe", detail: "Touch and spatial awareness.", x: 55, y: 24 },
      { name: "Occipital lobe", detail: "Processes what you see.", x: 82, y: 50 },
      { name: "Temporal lobe", detail: "Hearing, language and memory.", x: 50, y: 62 },
      { name: "Cerebellum", detail: "Balance and smooth, coordinated movement.", x: 78, y: 78 },
      { name: "Brainstem", detail: "Controls breathing, heartbeat and sleep.", x: 58, y: 90 },
    ],
    svg: (
      <g>
        <clipPath id="xp-brain"><path d="M70 170C40 110 90 40 170 42c50-30 120-10 150 40 40 10 55 60 25 95-20 25-60 25-90 20-30 20-90 25-120 0-20 0-50-10-65-27z" /></clipPath>
        <g clipPath="url(#xp-brain)"><rect x="0" y="0" width="400" height="300" fill="#f2d2a9" /><path d="M0 0H190L175 300H0z" fill="#f4c3b8" /><path d="M190 0H290L250 130L175 300z" fill="#c7e0b4" /><path d="M290 0H400V300H250L250 130z" fill="#b9cdea" /><path d="M0 190H175L250 130L250 300H0z" fill="#e6d28c" /></g>
        <path d="M70 170C40 110 90 40 170 42c50-30 120-10 150 40 40 10 55 60 25 95-20 25-60 25-90 20-30 20-90 25-120 0-20 0-50-10-65-27z" fill="none" stroke="#8a5d4a" strokeWidth="4" />
        <path d="M120 80c25 20 30 50 10 70M200 60c-10 30 5 55 30 65M260 90c-15 25-5 45 20 55" fill="none" stroke="#8a5d4a" strokeWidth="3" opacity=".5" />
        <path d="M240 215c35-10 80-5 90 25-20 25-70 25-100 0z" fill="#d8a0c0" stroke="#8a5d4a" strokeWidth="3" />
        <path d="M205 195l-5 75h38l-8-55z" fill="#c9b090" stroke="#8a5d4a" strokeWidth="3" />
      </g>
    ),
  },
  atom: {
    title: "An atom (Bohr model)",
    parts: [
      { name: "Nucleus", detail: "Protons and neutrons: almost all of the atom's mass in a tiny space.", x: 50, y: 50 },
      { name: "Proton", detail: "Positive charge. The number of protons is the atomic number.", x: 46, y: 46 },
      { name: "Neutron", detail: "No charge. Different numbers make different isotopes.", x: 55, y: 55 },
      { name: "Electron", detail: "Tiny, negative, and arranged in shells around the nucleus.", x: 84, y: 50 },
      { name: "Electron shell", detail: "An energy level; electrons jump between shells when they gain or lose energy.", x: 50, y: 14 },
    ],
    svg: (
      <g>
        {[70, 110, 140].map((r, i) => <ellipse key={r} cx="200" cy="150" rx={r + 20} ry={r} fill="none" stroke="#9aa7c7" strokeWidth="2" strokeDasharray="3 5" transform={`rotate(${i * 30} 200 150)`} />)}
        <circle cx="190" cy="142" r="16" fill="#e0525e" /><circle cx="212" cy="150" r="16" fill="#9aa7c7" /><circle cx="196" cy="162" r="16" fill="#e0525e" /><circle cx="206" cy="136" r="14" fill="#9aa7c7" />
        {[70, 110, 140].map((r, i) => (
          <circle key={r} r="7" fill="#3b78d8"><animateMotion dur={`${3 + i * 1.6}s`} repeatCount="indefinite" path={`M${200 + r + 20} 150a${r + 20} ${r} 0 1 1 -${2 * (r + 20)} 0a${r + 20} ${r} 0 1 1 ${2 * (r + 20)} 0`} rotate="auto" /></circle>
        ))}
      </g>
    ),
  },
  "solar-system": {
    title: "The solar system (not to scale)",
    parts: [
      { name: "Sun", detail: "A star: its gravity holds the whole system together.", x: 8, y: 50 },
      { name: "Earth", detail: "The third planet, and the only one known to have life.", x: 40, y: 52 },
      { name: "Mars", detail: "The red planet, with a thin atmosphere.", x: 52, y: 40 },
      { name: "Jupiter", detail: "The largest planet: a gas giant.", x: 72, y: 56 },
      { name: "Saturn", detail: "Famous for its rings of ice and rock.", x: 90, y: 42 },
    ],
    svg: (
      <g>
        <circle cx="30" cy="150" r="44" fill="#ffc83d" /><circle cx="30" cy="150" r="56" fill="#ffc83d" opacity=".25" />
        {[[110, 9, "#9a9a9a"], [160, 13, "#3b78d8"], [208, 10, "#d8663b"], [290, 30, "#d9a46a"], [360, 24, "#e6cf8c"]].map(([x, r, c], i) => (
          <g key={i}><ellipse cx="30" cy="150" rx={Number(x) - 30} ry={50 + i * 14} fill="none" stroke="#bbb" strokeWidth="1" strokeDasharray="2 5" /><circle cx={x as number} cy={150 + (i % 2 ? -22 : 22)} r={r as number} fill={c as string} /></g>
        ))}
        <ellipse cx="360" cy="128" rx="38" ry="8" fill="none" stroke="#c9b27a" strokeWidth="3" />
      </g>
    ),
  },
};

export const artIds = Object.keys(ART);
export function artFor(id: string): Art | null { return ART[id] ?? null; }
