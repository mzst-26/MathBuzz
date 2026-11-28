// Marks the step the learner is reading now (the one crossing the upper middle of the screen) with data-current, so
// the per-step tools of every other step can recede (app.css). Re-scans as sections arrive.
import { useEffect, type RefObject } from "react";

export function useCurrentStep(root: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const host = root.current;
    if (!host || typeof IntersectionObserver === "undefined") return;
    let cur: Element | null = null;
    const io = new IntersectionObserver((es) => {
      for (const e of es) {
        if (!e.isIntersecting || e.target === cur) continue;
        cur?.removeAttribute("data-current");
        cur = e.target;
        cur.setAttribute("data-current", "");
      }
    }, { rootMargin: "-35% 0px -55% 0px" });
    const seen = new WeakSet<Element>();
    const scan = () => host.querySelectorAll(".step").forEach((s) => { if (!seen.has(s)) { seen.add(s); io.observe(s); } });
    scan();
    const mo = new MutationObserver(scan);
    mo.observe(host, { childList: true, subtree: true });
    return () => { io.disconnect(); mo.disconnect(); cur?.removeAttribute("data-current"); };
  }, [root]);
}
