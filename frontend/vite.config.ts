import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, the API runs separately (uvicorn on :8080); in prod FastAPI serves dist/.
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: { manualChunks: { charts: ["recharts"], vendor: ["react", "react-dom", "react-router-dom", "@tanstack/react-query"] } },
    },
  },
  server: {
    host: true,
    proxy: { "/api": process.env.QD_API ?? "http://127.0.0.1:8080" },
  },
});
