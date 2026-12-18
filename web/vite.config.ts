import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development mode (npm run dev), proxy API requests to the local Python backend.
// Start the backend with:  python app.py --browser --port 8765
export default defineConfig({
  plugins: [react()],
  base: "./",
  server: { proxy: { "/api": "http://127.0.0.1:8765" }, fs: { allow: [".."] } }, // ../locales
  build: { outDir: "dist", emptyOutDir: true, chunkSizeWarningLimit: 1500 },
});
