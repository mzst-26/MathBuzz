// Shared state for every module screen: the module, refresh, and the shell's docks.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Module, UnitDetail } from "../lib/module";
import type { AskContext } from "../unit/UnitPage";
import { renderMarkdown } from "../lib/markdown";
import { isSpeaking, speakElement, stopSpeaking } from "../lib/speech";

export interface TocEntry { id: string; label: string; status?: "planned" | "writing" | "ready" | "failed" }

export interface ShellApi {
  moduleId: string;
  module: Module | null;
  refresh: () => Promise<void>;
  openTutor: (ctx?: AskContext | null) => void;
  openCreator: (prefill?: string) => void;
  /** A page that knows its own TOC (unit pages via unitToc) sets it; null = read headings from the DOM. */
  setToc: (toc: TocEntry[] | null) => void;
  /** Loaded unit pages, so search can reach their sections and steps. */
  rememberUnit: (u: UnitDetail) => void;
}

const noop = () => { /* outside a shell */ };
export const defaultShell: ShellApi = {
  moduleId: "", module: null, refresh: async () => { /* none */ }, openTutor: noop, openCreator: noop, setToc: noop, rememberUnit: noop,
};

export const ShellContext = createContext<ShellApi>(defaultShell);
export const useShell = () => useContext(ShellContext);

/** Markdown + KaTeX, sanitised (lib/markdown). */
export function Md({ text, className, citations = 0, inline = false }: { text: string; className?: string; citations?: number; inline?: boolean }) {
  const html = useMemo(() => {
    const h = renderMarkdown(text, { citations });
    return inline ? h.replace(/^<p>([\s\S]*)<\/p>\s*$/, "$1") : h;
  }, [text, citations, inline]);
  return inline
    ? <span className={className} dangerouslySetInnerHTML={{ __html: html }} />
    : <div className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}

/** Track a read-aloud started by a button: true until speech.ts reports it has stopped. */
export function useSpeaking(): [boolean, (el: HTMLElement | null) => void, () => void] {
  const [on, setOn] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearInterval(timer.current), []);
  const stop = useCallback(() => { window.clearInterval(timer.current); stopSpeaking(); setOn(false); }, []);
  const start = useCallback((el: HTMLElement | null) => {
    window.clearInterval(timer.current);
    stopSpeaking();
    speakElement(el);
    setOn(true);
    const t0 = Date.now();
    timer.current = window.setInterval(() => {
      if (Date.now() - t0 > 1500 && !isSpeaking()) { window.clearInterval(timer.current); setOn(false); }
    }, 500);
  }, []);
  return [on, start, stop];
}

/** The Study Hub "Listen" button (reads a page head or section aloud with lib/speech). */
export function Listen({ label = "Listen to the introduction", target }: { label?: string; target: () => HTMLElement | null }) {
  const [on, start, stop] = useSpeaking();
  return (
    <button type="button" className={`listen noread${on ? " on" : ""}`} onClick={() => (on ? stop() : start(target()))}>
      {on ? " Stop" : ` ${label}`}
    </button>
  );
}

export type { ReactNode };
