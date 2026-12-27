const crypto = require("node:crypto");
const path = require("node:path");
const { defineConfig } = require("@playwright/test");

// One random password per run, shared with the test server and the test workers.
process.env.E2E_PASSWORD ??= `E2e-${crypto.randomBytes(9).toString("base64url")}`;
const python = process.platform === "win32" ? "Scripts/python.exe" : "bin/python";

module.exports = defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  workers: 1, // the scenarios build on one another
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:8001",
    // Uses the installed Edge or Chrome, so no browser has to be downloaded.
    channel: process.env.E2E_BROWSER || "msedge",
    viewport: { width: 1280, height: 860 },
    screenshot: "only-on-failure",
  },
  webServer: {
    command: `"${path.join(__dirname, "..", "backend", ".venv", python)}" serve.py`,
    url: "http://localhost:8001/api/blockchain/status/",
    timeout: 120_000,
  },
});
