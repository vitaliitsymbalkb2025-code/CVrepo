import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev proxy mirrors nginx: only the public API is reachable, the browser talks to one origin.
declare const process: { env: Record<string, string | undefined> };
const API = process.env.API_TARGET ?? "http://127.0.0.1:8000"; // e.g. API_TARGET=https://host to preview against a running server

export default defineConfig({
  plugins: [react()],
  // fonts stay real files: the strict CSP (default-src 'self') blocks data: URLs
  build: { assetsInlineLimit: 0 },
  server: {
    port: 5174,
    proxy: {
      "/api/public": { target: API, changeOrigin: true, rewrite: (p) => (process.env.API_TARGET ? p : p.replace(/^\/api/, "")) },
      "/api/webhooks": { target: API, changeOrigin: true, rewrite: (p) => (process.env.API_TARGET ? p : p.replace(/^\/api/, "")) },
      "/feed/prom.yml": { target: API, changeOrigin: true, rewrite: () => "/public/feeds/prom.yml" },
    },
  },
});
