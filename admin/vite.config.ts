import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev server proxies like nginx does in production: the browser only ever talks to its own origin,
// so there is no CORS and no backend URL (or key) inside the bundle.
export default defineConfig({
  plugins: [react()],
  // fonts stay real files: the strict CSP (default-src 'self') blocks data: URLs
  build: { assetsInlineLimit: 0 },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", rewrite: (p) => p.replace(/^\/api/, "") },
      "/chat": { target: "http://127.0.0.1:8001" },
    },
  },
});
