// Research (backend/learnanything/api/research.py): the web setting, finding sources, answering the questions.
import { req } from "../lib/api";

export type SourceKind = "document" | "web" | "kiwix" | "model" | "learner";
export type Trust = "established" | "uncertain";

export interface ResearchSource {
  id: string; kind: SourceKind; title: string; url: string; trust: Trust; label: string;
  chunkIds: number[]; documentId: string | null;
}
export interface ResearchResult {
  documents: string[]; sufficient: boolean; questions: string[]; sources: ResearchSource[];
  basis: "documents" | "offline" | "web" | "knowledge" | "none"; needsSources: string[]; confident: string[];
  webUsed: boolean; request?: string; at?: number;
}
export interface TrustedSite { domain: string; name: string; label: string }
export interface ResearchSettings { webEnabled: boolean; sites: TrustedSite[] }
export interface ContextAnswer { question: string; answer: string }

export interface ResearchApi {
  settings: () => Promise<ResearchSettings>;
  setWeb: (webEnabled: boolean) => Promise<ResearchSettings>;
  last: (spaceId: string) => Promise<{ result: ResearchResult | null }>;
  find: (spaceId: string, request?: string) => Promise<{ result: ResearchResult }>;
  answer: (spaceId: string, answers: ContextAnswer[], request?: string) => Promise<{ result: ResearchResult }>;
}

const enc = encodeURIComponent;
export const researchApi: ResearchApi = {
  settings: () => req("GET", "/research/settings"),
  setWeb: (webEnabled) => req("PUT", "/research/settings", { webEnabled }),
  last: (s) => req("GET", `/spaces/${enc(s)}/research`),
  find: (s, request) => req("POST", `/spaces/${enc(s)}/research/find`, request ? { request } : {}),
  answer: (s, answers, request) => req("POST", `/spaces/${enc(s)}/research/context`, { answers, ...(request ? { request } : {}) }),
};

/** The words shown for how far a source can be trusted. */
export function trustLabel(s: Pick<ResearchSource, "kind" | "trust">): string {
  if (s.kind === "model") return "Not checked against a source";
  if (s.kind === "learner") return "Your own words";
  return s.trust === "established" ? "Sourced" : "Source not verified";
}
