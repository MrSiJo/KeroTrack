import adapter from "@sveltejs/adapter-static";
import { sveltekit } from "@sveltejs/kit/vite";
import { vitePreprocess } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    sveltekit({
      preprocess: vitePreprocess(),
      adapter: adapter({
        pages: "build",
        assets: "build",
        fallback: "index.html",
        precompress: false,
        strict: true,
      }),
      alias: {
        $lib: "src/lib",
      },
      // SvelteKit always emits an inline bootstrap <script> in index.html, so a
      // plain `script-src 'self'` blocks the app from starting. Hash mode writes
      // a <meta http-equiv="content-security-policy"> carrying the sha256 of that
      // script. nginx sends only the directives a meta tag cannot (see
      // nginx-frontend.conf). style-src keeps 'unsafe-inline' for Svelte's
      // inline styles, so kit adds no style hashes.
      csp: {
        mode: "hash",
        directives: {
          "default-src": ["self"],
          "script-src": ["self"],
          "style-src": ["self", "unsafe-inline"],
          "img-src": ["self", "data:"],
          "connect-src": ["self"],
          "object-src": ["none"],
          "base-uri": ["self"],
        },
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_URL ?? "http://localhost:9176",
        changeOrigin: true,
      },
    },
  },
  test: {
    include: ["src/**/*.{test,spec}.{js,ts}"],
    environment: "jsdom",
    setupFiles: ["./src/setupTests.ts"],
  },
});
