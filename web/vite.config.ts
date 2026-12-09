import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Im Entwicklungsmodus (npm run dev) laufen API-Aufrufe an das Python-Backend.
// Backend starten mit:  python analyzer.py --browser --port 8765
export default defineConfig({
  plugins: [react()],
  base: "./",
  server: { proxy: { "/api": "http://127.0.0.1:8765" }, fs: { allow: [".."] } }, // ../locales
  build: { outDir: "dist", emptyOutDir: true, chunkSizeWarningLimit: 1500 },
});
