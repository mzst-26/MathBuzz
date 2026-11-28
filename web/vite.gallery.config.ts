// Builds only the browser tools gallery, for scripts/check_tools_gallery.py (served with the app's real CSP).
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: { outDir: "/tmp/la-tools-gallery", emptyOutDir: true, sourcemap: false, chunkSizeWarningLimit: 5000,
    rollupOptions: { input: "tools-gallery.html" } },
});
