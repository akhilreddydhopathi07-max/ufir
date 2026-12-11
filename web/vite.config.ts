import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// UI v3 is served by FastAPI under /app (src/api/main.py). Everything is bundled: no CDN, no external font, no map tile.
// `npm run dev` proxies the API paths to a local uvicorn on port 8000.
const API = ["/session", "/me", "/overview", "/register", "/insights", "/review", "/patterns", "/reports", "/cases", "/case-list", "/documents", "/lists", "/health"];

export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: { outDir: "dist", emptyOutDir: true, sourcemap: false, assetsInlineLimit: 0 },
  server: { proxy: Object.fromEntries(API.map((p) => [p, "http://127.0.0.1:8000"])) },
});
