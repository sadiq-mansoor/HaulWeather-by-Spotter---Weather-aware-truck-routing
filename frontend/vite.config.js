import { defineConfig } from "vite";

export default defineConfig({
  base: process.env.VERCEL ? "/static/" : "/",
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
