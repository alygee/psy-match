import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3100",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], channel: "chrome" },
    },
  ],
  webServer: [
    {
      command: "node e2e/mock-public-api.mjs",
      url: "http://127.0.0.1:8100/api/v1/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "pnpm dev --port 3100 --hostname 127.0.0.1",
      url: "http://127.0.0.1:3100",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: { API_BASE_URL: "http://127.0.0.1:8100", SITE_URL: "http://127.0.0.1:3100" },
    },
  ],
});
