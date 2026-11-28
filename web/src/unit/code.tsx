//highlighted code shared by code blocks, the staged code panel and exercise solutions (Study Hub .code markup)
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { tokenize, type Token } from "../lib/highlight";
import { displayCode, remapLines } from "../lib/codeformat";

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [msg, setMsg] = useState(label);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const copy = async (e: React.MouseEvent<HTMLButtonElement>) => {
    const btn = e.currentTarget;
    try {
      await navigator.clipboard.writeText(text);
      setMsg("Copied");
    } catch {
      //fall back to selecting the code so the student can press Ctrl or Cmd and C (hub.js behaviour)
      const pre = btn.closest(".code")?.querySelector("pre");
      if (pre) {
        const r = document.createRange();
        r.selectNodeContents(pre);
        const s = getSelection();
        s?.removeAllRanges();
        s?.addRange(r);
      }
      setMsg("Selected: press Ctrl/Cmd+C");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setMsg(label), 2200);
  };
  return <button type="button" onClick={copy} aria-live="polite">{msg}</button>;
}

export function Toks({ line }: { line: Token[] }) {
  if (!line.length) {
    return <>{"​"}</>;
  }
  return <>{line.map((t, i) => (t.c ? <span key={i} className={t.c}>{t.v}</span> : <span key={i}>{t.v}</span>))}</>;
}

const wrapKey = "la:code-wrap";
const wrapEvent = "la:code-wrap";

//narrow screens wrap long lines by default; a choice made with the toggle is kept and shared by every panel
function readWrap(): boolean {
  try {
    const saved = localStorage.getItem(wrapKey);
    if (saved === "1" || saved === "0") {
      return saved === "1";
    }
  } catch {
    //storage can be blocked; fall through to the screen size
  }
  if (typeof matchMedia !== "function") {
    return false;
  }
  return matchMedia("(max-width: 600px)").matches;
}

export function useWrapPref(): [boolean, (v: boolean) => void] {
  const [wrap, setWrap] = useState(readWrap);
  useEffect(() => {
    const follow = () => setWrap(readWrap());
    addEventListener(wrapEvent, follow);
    return () => removeEventListener(wrapEvent, follow);
  }, []);
  const change = (v: boolean) => {
    setWrap(v);
    try {
      localStorage.setItem(wrapKey, v ? "1" : "0");
    } catch {
      //not saved, the toggle still works for this panel
    }
    dispatchEvent(new Event(wrapEvent));
  };
  return [wrap, change];
}

export function WrapToggle({ wrap, onChange }: { wrap: boolean; onChange: (v: boolean) => void }) {
  return <button type="button" className="cwrap-t" aria-pressed={wrap} onClick={() => onChange(!wrap)}>Wrap lines</button>;
}

//which sides of a scroller hide more content ("l", "r", "l r" or "")
export function useOverflowCue(ref: React.RefObject<HTMLElement | null>, deps: unknown[]): string {
  const [cue, setCue] = useState("");
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) {
      return;
    }
    const read = () => {
      const more = el.scrollWidth - el.clientWidth;
      const sides: string[] = [];
      if (more > 1 && el.scrollLeft > 1) {
        sides.push("l");
      }
      if (more > 1 && el.scrollLeft < more - 1) {
        sides.push("r");
      }
      setCue(sides.join(" "));
    };
    read();
    el.addEventListener("scroll", read, { passive: true });
    let ro: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(read);
      ro.observe(el);
    }
    return () => {
      el.removeEventListener("scroll", read);
      ro?.disconnect();
    };
    //eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return cue;
}

//a pre with one block per line; hl lines get the highlight band, on lines the hover band, others dim when dim is set.
//Line numbers in hl and on refer to the code as stored; the code is shown cleaned up (codeformat.ts)
export function CodeLines({ code, lang, hl, on, dim = false, numbers = false, wrap = false, label }: {
  code: string; lang?: string; hl?: ReadonlySet<number>; on?: ReadonlySet<number>; dim?: boolean; numbers?: boolean; wrap?: boolean; label?: string;
}) {
  const shown = useMemo(() => displayCode(code, lang), [code, lang]);
  const lines = useMemo(() => tokenize(shown.code, lang), [shown, lang]);
  const hlShown = useMemo(() => new Set(hl ? remapLines(hl, shown) : []), [hl, shown]);
  const onShown = useMemo(() => new Set(on ? remapLines(on, shown) : []), [on, shown]);
  const pre = useRef<HTMLPreElement>(null);
  const cue = useOverflowCue(pre, [shown, wrap]);
  const cls: string[] = [];
  if (numbers) {
    cls.push("numbered");
  }
  if (wrap) {
    cls.push("wrap");
  }
  return (
    <div className="cscroll" data-ovf={cue || undefined}>
      <pre ref={pre} className={cls.join(" ") || undefined} tabIndex={0} aria-label={label}>
        <code>
          {lines.map((line, k) => {
            const n = k + 1;
            const isHl = hlShown.has(n);
            const isOn = onShown.has(n);
            const names = ["cl"];
            if (isHl) {
              names.push("hl");
            }
            if (isOn) {
              names.push("on");
            }
            if (dim && !isHl && !isOn) {
              names.push("dim");
            }
            return <span key={k} className={names.join(" ")} data-n={numbers ? n : undefined}><Toks line={line} /></span>;
          })}
        </code>
      </pre>
      {cue.includes("r") ? <span className="cmore" aria-hidden="true">scroll →</span> : null}
    </div>
  );
}

//"line 5", "lines 5 to 8", "lines 2, 4 and 9"
export function linesLabel(lines: number[]): string {
  const xs = [...new Set(lines)].filter((x) => Number.isFinite(x)).sort((a, b) => a - b);
  if (!xs.length) {
    return "";
  }
  if (xs.length === 1) {
    return `Line ${xs[0]}`;
  }
  const contiguous = xs.every((x, i) => i === 0 || x === xs[i - 1] + 1);
  if (contiguous) {
    return `Lines ${xs[0]}–${xs[xs.length - 1]}`;
  }
  return `Lines ${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}
