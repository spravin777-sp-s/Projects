import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Backend runs on :5000. Proxy /api so the SPA can call relative URLs.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:5000",
    },
  },
});
