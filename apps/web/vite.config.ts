import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./tests/setup.ts",
    globals: true,
    exclude: ["tests/e2e/**", "node_modules/**", "dist/**"],
    css: true,
  },
  server: {
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
