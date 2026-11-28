import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the backend runs on :8765; `npm run dev` proxies the API to it.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 900,
    // An import that can't be resolved (e.g. a package missing from node_modules) must fail the build instead of
    // shipping a bare import the browser can't load (a blank page).
    rollupOptions: {
      onwarn(w: { code?: string; message: string }, warn: (w: unknown) => void) {
        if (w.code === "UNRESOLVED_IMPORT") throw new Error(w.message);
        warn(w);
      },
    },
  },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
  test: { environment: "jsdom" },
} as any);
