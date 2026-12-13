import { defineConfig } from "@playwright/test"
const offline =
  process.platform === "win32"
    ? ".\\.venv\\Scripts\\python.exe -m scripts.offline_ui"
    : "./.venv/bin/python -m scripts.offline_ui"

export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 12000 },
  use: {
    baseURL: "http://127.0.0.1:5183",
    channel: process.env.BROWSER_CHANNEL || "chrome",
    actionTimeout: 12000,
  },
  webServer: [
    {
      command: offline,
      cwd: "../backend",
      url: "http://127.0.0.1:8013/api/demo",
      timeout: 60000,
    },
    {
      command: offline + " --blocked",
      cwd: "../backend",
      url: "http://127.0.0.1:8014/api/demo",
      timeout: 60000,
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5183",
      env: { VITE_API_BASE_URL: "http://127.0.0.1:8013" },
      url: "http://127.0.0.1:5183",
    },
  ],
})
