import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

/** Where `npm run dev` proxies /api: `tells serve` on loopback at TELLS_API_PORT (default 8765, digits only). */
export function apiTarget(port = "8765"): string {
  const n = Number(port);
  if (!/^\d{1,5}$/.test(port) || n < 1 || n > 65535)
    throw new Error(`TELLS_API_PORT must be a port number from 1 to 65535, got "${port}"`);
  return `http://127.0.0.1:${n}`;
}

// server.allowedHosts stays at its default (localhost only): `true` would invite DNS rebinding.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: { proxy: { "/api": apiTarget(loadEnv(mode, ".", "TELLS_").TELLS_API_PORT) } },
  build: { outDir: "dist" },
}));
