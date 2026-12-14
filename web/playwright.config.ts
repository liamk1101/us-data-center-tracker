// UI screenshots (brief section 5). Uses the installed Microsoft Edge, so no browser download is needed.
// Serves the production build (npm run build) with `vite preview`, i.e. the real data in dist/data.
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: '../tests/ui',
  outputDir: './test-results/artifacts',
  timeout: 60_000,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:4173/',
    channel: process.env.PW_CHANNEL || 'msedge',
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  },
  webServer: {
    command: 'npx vite preview --port 4173 --strictPort',
    url: 'http://localhost:4173/',
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
