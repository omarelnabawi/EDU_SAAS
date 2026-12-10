import { defineConfig, devices } from "@playwright/test";

// BASE_URL must be reachable from inside the Playwright container, and the
// frontend bundle's NEXT_PUBLIC_API_URL must be reachable from there too.
export default defineConfig({
  testDir: "./tests",
  timeout: 180_000,
  expect: { timeout: 90_000 },
  retries: 0,
  workers: 1,
  reporter: [["list"], ["html", { outputFolder: "/out/report", open: "never" }]],
  outputDir: "/out/results",
  use: {
    baseURL: process.env.BASE_URL ?? "http://192.168.1.33:3000",
    locale: "ar-EG",
    trace: "off",
    screenshot: "on",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
});
