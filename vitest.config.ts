// Unit tests (tests/unit) and micro-benchmarks (tests/bench) of the card's logic, in Node.
// The browser tests are Playwright's: tests/e2e (behaviour) and tests/perf (performance).
import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import Icons from 'unplugin-icons/vite';
import { sharedViteConfig } from './shared-vite-config';

export default defineConfig({
  ...sharedViteConfig({
    plugins: [svelte(), Icons({ compiler: 'svelte' })],
  }),
  test: {
    include: ['tests/unit/**/*.test.ts'],
    environment: 'node',
    reporters: ['default', 'junit', 'json'],
    outputFile: {
      junit: 'reports/unit/junit.xml',
      json: 'reports/unit/results.json',
    },
    coverage: {
      provider: 'v8',
      include: ['src/utils/**/*.ts', 'src/stores/**/*.ts'],
      // Generated data, not logic
      exclude: ['src/utils/toolkit/pieceSprites.ts'],
      reporter: ['text-summary', 'html', 'json-summary'],
      reportsDirectory: 'reports/unit/coverage',
    },
    benchmark: {
      include: ['tests/bench/**/*.bench.ts'],
    },
  },
});
