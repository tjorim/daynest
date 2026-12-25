import { createHash } from "node:crypto";

import { defineConfig } from "@playwright/test";

// Every checkout has its own port (20000-29999, the same on each run), so a run never tests another worktree's app and
// worktrees can run browser tests side by side. PLAYWRIGHT_PORT overrides it.
const checkout = createHash("sha256")
  .update(import.meta.dirname)
  .digest()
  .readUInt32BE(0);
const port = Number(process.env.PLAYWRIGHT_PORT ?? 20_000 + (checkout % 10_000));
const baseURL = `http://localhost:${port}`;

export default defineConfig({
  testDir: "./e2e",
  // Stop repeated matrix failures early on PRs; main/manual runs retain full diagnostics.
  maxFailures: process.env.CI && process.env.GITHUB_EVENT_NAME === "pull_request" ? 3 : undefined,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL,
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  webServer: {
    // Built with the MSW mock service worker baked in (VITE_MSW is read at
    // build time, not just dev time), so the suite is fully self-contained —
    // no real backend, database, or credentials required. The mocked
    // MockAuthProvider (src/mocks/MockAuthProvider.tsx) starts already
    // authenticated as MOCK_USER by default, so specs don't need to log in.
    command: `pnpm build:mock && pnpm preview --port ${port} --strictPort`,
    url: baseURL,
    timeout: 120_000,
  },
});
