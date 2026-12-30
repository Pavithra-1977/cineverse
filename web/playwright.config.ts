import { defineConfig, devices } from "@playwright/test";

/**
 * Needs the backend and website running, and an administrator account.
 * See docs/phase-2-guide.md. These tests create accounts, so never run them on a live site.
 */
export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  timeout: 45_000,
  retries: 0,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.E2E_URL ?? "http://localhost:5173",
    channel: process.env.E2E_CHANNEL,
    actionTimeout: 10_000,
    screenshot: "only-on-failure",
  },
});
