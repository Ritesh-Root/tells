import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// server.allowedHosts stays at its default (localhost only): `true` would invite DNS rebinding.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8765" } },
  build: { outDir: "dist" },
});
