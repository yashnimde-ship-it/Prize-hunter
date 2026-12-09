import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "./src") } },
  // Built assets are served by FastAPI from web/frontend/dist.
  build: { outDir: "dist", emptyOutDir: true },
  server: {
    port: 5173,
    // `npm run dev` gives hot reload while the Python API keeps serving /api.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
