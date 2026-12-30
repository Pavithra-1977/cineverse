import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import vercel from "./vercel.json" with { type: "json" };

// "npm run preview" sends the same safety headers as the public site, so a page they would
// break is noticed here first. Only this computer's own backend is added to the list.
const headers = Object.fromEntries(
  vercel.headers[0]!.headers.map(({ key, value }) => [
    key,
    value.replace("connect-src", "connect-src http://localhost:* http://127.0.0.1:* ws://localhost:*").replace("img-src", "img-src http://127.0.0.1:*"),
  ]),
);

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true, headers },
  // Small fonts stay separate files, because the safety headers refuse fonts inside the CSS.
  // The 3D view is one large file, downloaded only when someone opens it.
  build: { assetsInlineLimit: 0, chunkSizeWarningLimit: 1000 },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    env: {
      VITE_API_URL: "http://api.test",
      VITE_SUPABASE_URL: "http://supabase.test",
      VITE_SUPABASE_PUBLISHABLE_KEY: "test",
    },
  },
});
