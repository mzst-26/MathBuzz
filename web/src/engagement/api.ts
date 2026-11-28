// Engagement Centre API client (backend: api/engagement.py).
import { req } from "../lib/api";

export type Evidence = "demonstrated" | "assumed";
export type FeedbackKind = "section" | "step" | "visual" | "tutor" | "exercise" | "video" | "answer";
export type FeedbackTarget = { kind: FeedbackKind; id: string; unitId?: string; conceptId?: string };
export type CorrectionState = "understood" | "struggling" | "gap" | "clear";
export type EventKind = "question" | "selection" | "feedback" | "exercise" | "completion" | "revision" | "struggle" | "view" | "study" | "experience";

export interface ProfileItem { conceptId: string; name: string; evidence: Evidence; corrected: boolean; why: string }
export interface MisconceptionItem extends ProfileItem { id: string; description: string; count: number }
export interface RevisionItem extends ProfileItem { due: number }
export interface CuriousItem { topic: string; conceptId: string; count: number; evidence: Evidence }
export interface Recommendation { pace: "quick" | "steady" | "thorough"; chunk: "small" | "medium" | "large"; difficulty: "easier" | "same" | "harder"; evidence: Evidence; basis: string[] }
export interface LearnerProfile {
  understood: ProfileItem[]; struggling: ProfileItem[]; gaps: ProfileItem[]; misconceptions: MisconceptionItem[];
  revisionDue: RevisionItem[]; curious: CuriousItem[]; recommendation: Recommendation; corrections: Record<string, string>;
}
export interface InsightItem { conceptId: string; name: string; reason: string; evidence: Evidence; action: string }
export interface Insights { reviseNext: InsightItem[]; teachNext: InsightItem[]; repeatedDifficulties: InsightItem[]; recommendation: Recommendation; empty: boolean }
export interface StudySession { t: number; unitId: string; unitTitle: string; plannedMin: number; activeSec: number; wallSec: number; pauses: number; sectionsReached: number; sectionsTotal: number; focus: "good" | "ok" | "low" | "short"; endedBy: string }
export interface TimelineItem { t: number; kind: string; text: string }
export interface EngagementSettings { retentionDays: number; choices: number[]; groups: string[] }

const enc = encodeURIComponent;
const base = (spaceId: string) => `/spaces/${enc(spaceId)}/engagement`;

export const engagementApi = {
  profile: (spaceId: string) => req<LearnerProfile>("GET", `${base(spaceId)}/profile`),
  insights: (spaceId: string) => req<Insights>("GET", `${base(spaceId)}/insights`),
  study: (spaceId: string) => req<{ sessions: StudySession[] }>("GET", `${base(spaceId)}/study`),
  timeline: (spaceId: string) => req<{ items: TimelineItem[] }>("GET", `${base(spaceId)}/timeline`),
  event: (spaceId: string, kind: EventKind, payload: Record<string, string | number | boolean> = {}) =>
    req<{ ok: boolean }>("POST", `${base(spaceId)}/events`, { kind, payload }),
  feedback: (spaceId: string, target: FeedbackTarget, verdict: "up" | "down", note = "") =>
    req<{ ok: boolean }>("POST", `${base(spaceId)}/feedback`, { target, verdict, note }),
  correct: (spaceId: string, conceptId: string, state: CorrectionState) =>
    req<{ ok: boolean }>("POST", `${base(spaceId)}/correct`, { conceptId, state }),
  exportData: (spaceId: string) => req<Record<string, unknown>>("GET", `${base(spaceId)}/export`),
  deleteData: (spaceId: string, kind?: string) =>
    req<{ ok: boolean; deleted: number }>("POST", `${base(spaceId)}/delete`, kind ? { kind, confirm: true } : { confirm: true }),
  settings: () => req<EngagementSettings>("GET", "/engagement/settings"),
  setRetention: (retentionDays: number) => req<{ retentionDays: number; removed: number }>("PUT", "/engagement/settings", { retentionDays }),
};
export type EngagementApi = typeof engagementApi;
