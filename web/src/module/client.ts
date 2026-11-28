// One place where the module UI gets its data: the real API, or the fixtures in mock mode (?mock=1).
import { api, moduleApi, type Doc, type SystemInfo } from "../lib/api";
import { isMock, mockDocsApi, mockModuleApi } from "./mock";

export type ModuleApi = typeof moduleApi;

export interface DocsApi {
  system: () => Promise<SystemInfo>;
  documents: (spaceId: string) => Promise<Doc[]>;
  upload: (spaceId: string, files: File[]) => Promise<{ filename: string; ok: boolean; error?: string; duplicate?: boolean }[]>;
  deleteDocument: (docId: string) => Promise<unknown>;
  retryDocument: (docId: string) => Promise<unknown>;
  fileUrl: (docId: string, page?: number | null) => string;
}

const realDocs: DocsApi = {
  system: api.system, documents: api.documents, upload: api.upload,
  deleteDocument: api.deleteDocument, retryDocument: api.retryDocument, fileUrl: api.fileUrl,
};

/** The module API in use (decided per call so ?mock=1 works without a reload). */
export const mapi: ModuleApi = new Proxy({} as ModuleApi, {
  get: (_t, k: string) => (isMock() ? mockModuleApi : moduleApi)[k as keyof ModuleApi],
});

export const docsApi: DocsApi = new Proxy({} as DocsApi, {
  get: (_t, k: string) => (isMock() ? mockDocsApi : realDocs)[k as keyof DocsApi],
});

export const errText = (e: unknown, fallback = "Something went wrong."): string =>
  e instanceof Error && e.message ? e.message : fallback;
