import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 120_000,
  expect: {
    timeout: 15_000,
  },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.QA_BASE_URL || "http://127.0.0.1:8080",
    trace: "off",
    video: "off",
    screenshot: "off",
  },
});
