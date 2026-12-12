import { redact } from "@tanstack/redact/vite";
import path from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { paraglideVitePlugin } from "@inlang/paraglide-js";
import packageJson from "./package.json";

export default defineConfig(({ command }) => ({
  plugins: [
    redact({
      preset: "full",
      environments: ["client"],
      // Client-only mount; no Activity boundaries or Fragment DOM refs are used.
      features: { hydration: false, activity: false, fragmentRefs: false },
    }),
    react(),
    tailwindcss(),
    paraglideVitePlugin({
      project: "./project.inlang",
      outdir: "./src/paraglide",
      // Dev and build share outdir, so both write real files: Paraglide's virtual modules
      // only resolve in the process that wrote them. Dev groups messages because one module
      // per message makes page loads several times slower.
      outputStructure: "message-modules",
      messageModuleSize: command === "serve" ? 100 : 1,
      strategy: ["globalVariable", "baseLocale"],
      emitTsDeclarations: true,
    }),
  ],
  define: {
    __APP_VERSION__: JSON.stringify(packageJson.version),
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: true,
    port: 4173,
    proxy: {
      "/api": {
        target: "http://backend:8000",
        changeOrigin: true,
      },
    },
  },
}));
