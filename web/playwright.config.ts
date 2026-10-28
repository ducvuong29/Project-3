import { defineConfig, devices } from "@playwright/test";

const E2E_BACKEND_URL = "http://127.0.0.1:4100";

// NEXT_PUBLIC_* values are inlined at build time, so the e2e run rebuilds the
// app against the fake auth+API backend instead of any real Supabase project.
export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  reporter: "list",
  // The fake backend keeps one mutable scenario/jobs/documents state per
  // process, so spec files must not reset it while another file is polling.
  workers: 1,
  use: { baseURL: "http://localhost:3000" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "node e2e/fake-backend.mjs",
      url: `${E2E_BACKEND_URL}/healthz`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: "npm run build && npm run start",
      url: "http://localhost:3000",
      reuseExistingServer: false,
      timeout: 240_000,
      env: {
        NEXT_PUBLIC_SUPABASE_URL: E2E_BACKEND_URL,
        NEXT_PUBLIC_SUPABASE_ANON_KEY: "e2e-anon-key",
        NEXT_PUBLIC_API_URL: E2E_BACKEND_URL,
      },
    },
  ],
});
