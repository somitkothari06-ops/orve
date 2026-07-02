import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 3000,
    strictPort: true,
    // In dev the API lives on :8000; proxy same-origin "/api" calls to it so the
    // frontend uses identical relative paths in dev and production.
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
  build: {
    rollupOptions: {
      output: {
        // Recharts + d3 are the bulk of the bundle — split them into their own
        // chunk so the app shell loads without waiting on the charting library.
        manualChunks: (id) => (id.includes("node_modules/recharts") || id.includes("node_modules/d3") || id.includes("node_modules/victory") ? "charts" : undefined),
      },
    },
  },
});
