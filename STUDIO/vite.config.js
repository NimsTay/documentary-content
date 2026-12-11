// Vite dev server for the React app
// Every /api and /files request is sent on to the bridge server (server.js) on port 4000
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:4000",
      "/files": "http://localhost:4000",
    },
  },
});
