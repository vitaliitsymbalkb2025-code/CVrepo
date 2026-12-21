import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev proxy mirrors nginx: only the public API is reachable, the browser talks to one origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      "/api/public": { target: "http://127.0.0.1:8000", rewrite: (p) => p.replace(/^\/api/, "") },
      "/api/webhooks": { target: "http://127.0.0.1:8000", rewrite: (p) => p.replace(/^\/api/, "") },
      "/feed/prom.yml": { target: "http://127.0.0.1:8000", rewrite: () => "/public/feeds/prom.yml" },
    },
  },
});
