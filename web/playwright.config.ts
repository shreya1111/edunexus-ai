import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 70000,
  expect: { timeout: 7500 },
  workers: 1,
  reporter: "list",
  use: {
    baseURL: process.env.E2E_URL || "http://127.0.0.1:8092",
    screenshot: "only-on-failure",
    actionTimeout: 8500,
  },
  projects: ["chromium", "firefox", "webkit"].map((name) => ({
    name,
    use: { browserName: name as "chromium" | "firefox" | "webkit" },
  })),
});
