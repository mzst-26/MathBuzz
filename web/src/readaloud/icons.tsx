// Tiny line icons for the Read Aloud controls (currentColor, 14 px, decorative: the buttons carry the labels)
import type { ReactNode } from "react";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg className="ra-ic" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.6"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{children}</svg>
  );
}
export const PlayIcon = () => <Icon><path d="M5 3l8 5-8 5z" fill="currentColor" /></Icon>;
export const PauseIcon = () => <Icon><path d="M5.5 3v10M10.5 3v10" /></Icon>;
export const StopIcon = () => <Icon><rect x="3.5" y="3.5" width="9" height="9" rx="1" fill="currentColor" /></Icon>;
export const BackIcon = () => <Icon><path d="M4 3v10M13 3L6.5 8 13 13z" /></Icon>;
export const ForwardIcon = () => <Icon><path d="M12 3v10M3 3l6.5 5L3 13z" /></Icon>;
export const MinusIcon = () => <Icon><path d="M4 8h8" /></Icon>;
export const PlusIcon = () => <Icon><path d="M4 8h8M8 4v8" /></Icon>;
export const GearIcon = () => (
  <Icon>
    <circle cx="8" cy="8" r="2.2" />
    <path d="M8 1.8v2M8 12.2v2M1.8 8h2M12.2 8h2M3.6 3.6l1.4 1.4M11 11l1.4 1.4M12.4 3.6L11 5M5 11l-1.4 1.4" />
  </Icon>
);
