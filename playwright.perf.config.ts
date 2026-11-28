// Card performance tests (tests/perf): the production build in a stand-in for Anki's
// reviewer, one test at a time so the numbers don't compete for the CPU.
// Run with npm run test:perf (it builds the card media first).
import { defineConfig, devices } from '@playwright/test';

const PORT = Number(process.env.PERF_PORT ?? 5199);

export default defineConfig({
  testDir: './tests/perf',
  testMatch: '**/*.perf.ts',
  outputDir: './test-results/perf',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 10 * 60_000,
  reporter: [['list'], ['json', { outputFile: 'reports/perf/playwright.json' }]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    ...devices['Desktop Chrome'],
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: 'npx tsx tests/perf/harness/server.ts',
    url: `http://localhost:${PORT}/reviewer.html`,
    reuseExistingServer: !process.env.CI,
    stdout: 'pipe',
  },
});
