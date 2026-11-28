// The "Video" button on every section heading and every step's control row (next to Listen / Ask). It reads the
// unit's video index, so it says "Watch video" once a version exists and "Making video…" while one is being made.
import { targetOf, useVideoGroup } from "./api";

export function VideoButton({ unitId, sectionId, stepId, open, onToggle, what }: {
  unitId: string; sectionId: string; stepId?: string | null; open: boolean; onToggle: () => void; what: string;
}) {
  const g = useVideoGroup(unitId, targetOf(sectionId, stepId));
  const making = !!g?.active;
  const has = !!g?.versions.some((v) => v.status === "done");
  const label = making ? "Making video…" : has ? "Watch video" : "Video";
  return (
    <button type="button" className={`svid vbtn noread${making ? " busy" : ""}`} aria-expanded={open}
            aria-label={`${label}: ${what}`} onClick={onToggle}>{label}</button>
  );
}
