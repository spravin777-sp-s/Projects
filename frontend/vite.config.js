import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

// Backend runs on :5000. Proxy /api so the SPA can call relative URLs.
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg"],
      manifest: {
        name: "CropTech Console",
        short_name: "CropTech",
        description: "Real-time AI-powered agricultural intelligence for farmers.",
        theme_color: "#1f6f43",
        background_color: "#f7f8f5",
        display: "standalone",
        start_url: "/",
        scope: "/",
        icons: [
          {
            src: "icon-192.svg",
            sizes: "192x192",
            type: "image/svg+xml",
            purpose: "any maskable",
          },
          {
            src: "icon-512.svg",
            sizes: "512x512",
            type: "image/svg+xml",
            purpose: "any maskable",
          },
        ],
      },
      workbox: {
        // Cache the app shell + API responses for offline use (Part N.6)
        globPatterns: ["**/*.{js,css,html,svg,png,woff2}"],
        runtimeCaching: [
          {
            // Stale-while-revalidate for API GETs (weather, dashboard, tasks)
            urlPattern: /^\/api\/(weather|dashboard|tasks|notifications|gamification)/,
            handler: "StaleWhileRevalidate",
            options: {
              cacheName: "api-cache",
              expiration: { maxEntries: 50, maxAgeSeconds: 86400 },
            },
          },
          {
            // NetworkFirst for auth (don't want stale auth)
            urlPattern: /^\/api\/auth/,
            handler: "NetworkFirst",
            options: { cacheName: "auth-cache" },
          },
        ],
      },
      devOptions: {
        enabled: true,
        type: "module",
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:5000",
    },
  },
});
