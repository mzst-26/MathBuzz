// The typed client for backend/learnanything/api/sharing.py (course packages and the optional local network link).
import { ApiError, apiToken, req } from "../lib/api";

export interface PreviewUnit { title: string; sections: number }
export interface Conflict { spaceId: string; title: string; reasons: string[] }
export interface Preview {
  title: string; description: string; level: string; subject: string; courseId: string; createdAt: number | null;
  createdWith: { app?: string; version?: string }; packageVersion: number; schemaVersion: number;
  upgradedFrom: number | null; counts: Record<string, number>; units: PreviewUnit[]; warnings: string[];
  fingerprint: string; size: number;
  verification: { files: number; hashesOk: boolean; schemaOk: boolean; linksOk: boolean };
  conflicts: Conflict[];
}
export type InspectResult = { ok: true; preview: Preview; uploadId: string } | { ok: false; errors: string[] };
export interface ImportDone {
  spaceId: string; title: string; mode: "copy" | "replace"; replacedUnits: number; units: number; warnings: string[];
}
export interface LanInfo {
  active: boolean; url?: string; port?: number; expiresAt?: number; secondsLeft?: number; downloads?: number; filename?: string;
}
export interface ExportedFile { blob: Blob; filename: string }

export interface SharingApi {
  exportCourse: (spaceId: string, partial: boolean) => Promise<ExportedFile>;
  inspect: (file: File) => Promise<InspectResult>;
  importCourse: (uploadId: string, mode: string, confirm: boolean) => Promise<ImportDone>;
  lanStart: (spaceId: string, partial: boolean) => Promise<LanInfo>;
  lanStatus: () => Promise<LanInfo>;
  lanStop: () => Promise<LanInfo>;
}

const enc = encodeURIComponent;

/** The file name in a Content-Disposition header, or a safe default. */
export function filenameOf(header: string | null): string {
  const found = /filename="?([^";]+)"?/i.exec(header ?? "");
  const name = found ? found[1].replace(/[^A-Za-z0-9._-]/g, "-") : "";
  return name.endsWith(".lacourse") ? name : "course.lacourse";
}

export const sharingApi: SharingApi = {
  // the export is a file, so it is read as a blob here instead of through req (which reads JSON)
  exportCourse: async (spaceId, partial) => {
    const r = await fetch(`/api/sharing/${enc(spaceId)}/export${partial ? "?partial=true" : ""}`, {
      method: "POST", headers: { "x-la-token": apiToken() },
    });
    if (!r.ok) {
      let msg = `Export failed (${r.status})`;
      try { msg = (await r.json()).detail ?? msg; } catch { /* not JSON */ }
      throw new ApiError(r.status, msg);
    }
    return { blob: await r.blob(), filename: filenameOf(r.headers.get("content-disposition")) };
  },
  inspect: (file) => {
    const fd = new FormData();
    fd.append("file", file, file.name);
    return req<InspectResult>("POST", "/sharing/inspect", fd);
  },
  importCourse: (uploadId, mode, confirm) => req<ImportDone>("POST", "/sharing/import", { uploadId, mode, confirm }),
  lanStart: (spaceId, partial) => req<LanInfo>("POST", `/sharing/${enc(spaceId)}/lan`, { enable: true, partial }),
  lanStatus: () => req<LanInfo>("GET", "/sharing/lan"),
  lanStop: () => req<LanInfo>("DELETE", "/sharing/lan"),
};
