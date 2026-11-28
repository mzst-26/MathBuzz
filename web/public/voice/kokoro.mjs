/* Ported from the Study Hub (site/assets/js/voice/kokoro.mjs, the user's own project), with paths changed for
   Learn Anything: the phonemizer is served from /vendor/phonemizer/.
   Kokoro-82M text-to-speech, fully local. Text → normalised English → espeak-ng phonemes
   (vendor/phonemizer, Apache-2.0 wrapper) → Kokoro token ids (vocab.json) → ONNX model (vendor/ort) → 24 kHz audio.
   Normalisation and phoneme fixes are ported from kokoro-js 1.2.1 (Apache-2.0, hexgrad/kokoro).
   Sentence splitting for playback happens on the main thread (web/src/lib/voice.ts). */

import { phonemize as espeak } from '../vendor/phonemizer/phonemizer.js';

export const SAMPLE_RATE = 24000;
function splitNum(m) { // years and times: "1990" -> "19 90", "3:05" -> "3 oh 5"
  if (m.includes('.')) return m;
  if (m.includes(':')) { const [h, mi] = m.split(':').map(Number); return mi === 0 ? `${h} o'clock` : mi < 10 ? `${h} oh ${mi}` : `${h} ${mi}`; }
  const year = parseInt(m.slice(0, 4), 10);
  if (year < 1100 || year % 1000 < 10) return m;
  const left = m.slice(0, 2), right = parseInt(m.slice(2, 4), 10), s = m.endsWith('s') ? 's' : '';
  if (year % 1000 >= 100 && year % 1000 <= 999) { if (right === 0) return `${left} hundred${s}`; if (right < 10) return `${left} oh ${right}${s}`; }
  return `${left} ${right}${s}`;
}
function money(m) {
  const unit = m[0] === '$' ? 'dollar' : 'pound';
  if (isNaN(Number(m.slice(1)))) return `${m.slice(1)} ${unit}s`;
  if (!m.includes('.')) return `${m.slice(1)} ${unit}${m.slice(1) === '1' ? '' : 's'}`;
  const [b, c] = m.slice(1).split('.'), cents = parseInt(c.padEnd(2, '0'), 10);
  return `${b} ${unit}${b === '1' ? '' : 's'} and ${cents} ${m[0] === '$' ? (cents === 1 ? 'cent' : 'cents') : (cents === 1 ? 'penny' : 'pence')}`;
}
function decimal(m) { const [a, b] = m.split('.'); return `${a} point ${b.split('').join(' ')}`; }

export function normalise(t) {
  return t.replace(/[‘’]/g, "'").replace(/«/g, '“').replace(/»/g, '”').replace(/[“”]/g, '"')
    .replace(/\(/g, '«').replace(/\)/g, '»').replace(/[^\S \n]/g, ' ').replace(/  +/g, ' ')
    .replace(/\bD[Rr]\.(?= [A-Z])/g, 'Doctor').replace(/\b(?:Mr\.|MR\.(?= [A-Z]))/g, 'Mister')
    .replace(/\b(?:Ms\.|MS\.(?= [A-Z]))/g, 'Miss').replace(/\b(?:Mrs\.|MRS\.(?= [A-Z]))/g, 'Mrs')
    .replace(/\betc\.(?! [A-Z])/gi, 'etc').replace(/\b(y)eah?\b/gi, "$1e'a")
    .replace(/\d*\.\d+|\b\d{4}s?\b|(?<!:)\b(?:[1-9]|1[0-2]):[0-5]\d\b(?!:)/g, splitNum)
    .replace(/(?<=\d),(?=\d)/g, '')
    .replace(/[$£]\d+(?:\.\d+)?(?: hundred| thousand| (?:[bm]|tr)illion)*\b|[$£]\d+\.\d\d?\b/gi, money)
    .replace(/\d*\.\d+/g, decimal).replace(/(?<=\d)-(?=\d)/g, ' to ').replace(/(?<=\d)S/g, ' S')
    .replace(/(?<=[BCDFGHJ-NP-TV-Z])'?s\b/g, "'S").replace(/(?<=X')S\b/g, 's')
    .replace(/(?:[A-Za-z]\.){2,} [a-z]/g, m => m.replace(/\./g, '-')).replace(/(?<=[A-Z])\.(?=[A-Z])/gi, '-').trim();
}

const PUNCT = /(\s*[;:,.!?¡¿—…"«»“”(){}[\]]+\s*)+/g;

export async function toPhonemes(text, voice = 'af_heart') {
  const lang = voice[0] === 'b' ? 'en' : 'en-us';   // espeak "en" = British English
  const t = normalise(text), parts = [];
  let last = 0;
  for (const m of t.matchAll(PUNCT)) {
    if (last < m.index) parts.push({ p: false, s: t.slice(last, m.index) });
    if (m[0].length) parts.push({ p: true, s: m[0] });
    last = m.index + m[0].length;
  }
  if (last < t.length) parts.push({ p: false, s: t.slice(last) });
  const out = (await Promise.all(parts.map(async x => x.p ? x.s : (await espeak(x.s, lang)).join(' ')))).join('');
  let ph = out.replace(/kəkˈoːɹoʊ/g, 'kˈoʊkəɹoʊ').replace(/kəkˈɔːɹəʊ/g, 'kˈəʊkəɹəʊ').replace(/ʲ/g, 'j')
    .replace(/r/g, 'ɹ').replace(/x/g, 'k').replace(/ɬ/g, 'l').replace(/(?<=[a-zɹː])(?=hˈʌndɹɪd)/g, ' ')
    .replace(/ z(?=[;:,.!?¡¿—…"«»“” ]|$)/g, 'z');
  if (lang === 'en-us') ph = ph.replace(/(?<=nˈaɪn)ti(?!ː)/g, 'di');
  return ph.trim();
}

export function toIds(ph, vocab) {
  const ids = [];
  for (const ch of ph) if (vocab[ch] !== undefined) ids.push(vocab[ch]);
  return ids.slice(0, 510);
}

/* Run one chunk. ort = onnxruntime module, session = InferenceSession, style = Float32Array(510*256). */
export async function synth(ort, session, ids, style, speed = 1) {
  const n = Math.min(Math.max(ids.length - 1, 0), 509); // official Kokoro: style row = phoneme count - 1
  const tokens = new ort.Tensor('int64', BigInt64Array.from([0, ...ids, 0].map(BigInt)), [1, ids.length + 2]);
  const feeds = {};
  const [inTok, inStyle, inSpeed] = session.inputNames; // tokens|input_ids, style, speed
  feeds[inTok] = tokens;
  feeds[inStyle] = new ort.Tensor('float32', style.slice(n * 256, n * 256 + 256), [1, 256]);
  feeds[inSpeed] = new ort.Tensor('float32', Float32Array.from([speed]), [1]);
  const out = await session.run(feeds);
  return out[session.outputNames[0]].data; // Float32Array, 24 kHz mono
}
