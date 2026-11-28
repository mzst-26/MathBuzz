// Plain-words labels for the Engagement Centre (pure, tested).
import type { Evidence, Recommendation } from "./api";

export const evidenceLabel = (e: Evidence): string => (e === "demonstrated" ? "Shown by your work" : "Assumed");

export const retentionLabel = (days: number): string => (days === 0 ? "Keep until I delete" : `Keep ${days} days`);

export const deleteGroups: { id: string; label: string; help: string }[] = [
  { id: "events", label: "Questions, selections and views", help: "The record of what you asked and selected." },
  { id: "feedback", label: "Thumbs and notes", help: "Your feedback on explanations, visuals and answers." },
  { id: "corrections", label: "Profile corrections", help: "What you told us the profile got wrong." },
  { id: "mastery", label: "Mastery and misconceptions", help: "Scores per concept and the mistakes spotted. Revision dates go too." },
  { id: "activity", label: "Step and exercise history", help: "Got it / shaky / lost marks, explanations you checked, exercise attempts." },
];

export function recommendationLine(r: Recommendation): string {
  const pace = { quick: "a quicker pace", steady: "a steady pace", thorough: "a slower, thorough pace" }[r.pace];
  const chunk = { small: "small pieces", medium: "medium pieces", large: "bigger pieces" }[r.chunk];
  const level = { easier: "easier questions first", same: "the current difficulty", harder: "harder questions" }[r.difficulty];
  return `${pace[0].toUpperCase()}${pace.slice(1)}, ${chunk}, ${level}.`;
}

export function timeText(t: number, now = Date.now()): string {
  const s = Math.max(0, Math.round(now / 1000 - t));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} days ago`;
}
