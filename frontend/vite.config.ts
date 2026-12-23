import { defineConfig } from "vite";
import preact from "@preact/preset-vite";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  resolve: {
    alias: [
      { find: "react-dom/test-utils", replacement: "preact/test-utils" },
      {
        find: /^react-dom$/,
        replacement: fileURLToPath(new URL("./preact-dom.ts", import.meta.url)),
      },
      { find: "react-dom", replacement: "preact/compat" },
      { find: "react/jsx-runtime", replacement: "preact/jsx-runtime" },
      { find: "react/jsx-dev-runtime", replacement: "preact/jsx-dev-runtime" },
      { find: "react", replacement: "preact/compat" },
    ],
  },
  plugins: [preact({ reactAliasesEnabled: false }), tailwindcss()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
