import {defineConfig} from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: '*.e2e.ts',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:8766',
    browserName: 'chromium',
    launchOptions: {
      executablePath: process.env.CHROMIUM_BIN || undefined,
      chromiumSandbox: true,
    },
  },
  webServer: {
    command: '../.venv/bin/python ../scripts/e2e_server.py',
    url: 'http://127.0.0.1:8766/',
    reuseExistingServer: false,
    timeout: 15000,
  },
})
