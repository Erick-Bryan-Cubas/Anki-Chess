// Helpers of the card performance tests: the card's sides as Anki renders them, the
// stand-in reviewer, CPU profiles and the metrics written to reports/perf.
import fs from 'node:fs';
import path from 'node:path';
import type { CDPSession, Page } from '@playwright/test';

const ROOT = path.resolve(import.meta.dirname, '../..');
const TEMPLATES = path.join(ROOT, 'src/anki_templates');
const pkg = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf-8'));
const defaultConfig = JSON.parse(
  fs.readFileSync(path.join(TEMPLATES, 'default_config.json'), 'utf-8'),
);

export const LABEL = process.env.PERF_LABEL ?? 'latest';
export const RUNS = Number(process.env.PERF_RUNS ?? 5);
export const SESSION_CARDS = Number(process.env.PERF_SESSION_CARDS ?? 40);
const RAW = path.join(ROOT, 'reports/perf/raw', LABEL);

// CPU profiles: a desktop, and a mid-range phone (Chrome DevTools' "4x slowdown")
export const PROFILES = {
  desktop: { cpu: 1, viewport: { width: 1280, height: 900 } },
  mobile: { cpu: 4, viewport: { width: 412, height: 915 } },
} as const;
export type Profile = keyof typeof PROFILES;

const fixture = (name: string) => fs.readFileSync(path.join(ROOT, name), 'utf-8');
// The first exercise of a gamebook study: a puzzle with a FEN and a variation
const firstGame = (pgn: string) => pgn.split(/\n\n\n(?=\[Event)/)[0];
export const PGNS = {
  puzzle: firstGame(fixture('addon/tests/fixtures/pl05a.pgn')),
  chesscom: fixture('addon/tests/fixtures/chesscom_review.pgn'),
  // A Lichess game analysed by the computer: an eval on each move and 52 variations
  big: fixture('addon/tests/fixtures/lichess_analysed.pgn'),
};

const escapeHtml = (text: string) =>
  text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** The front of a card as Anki renders the AnkiChess template (fields filled, config inlined). */
export function frontHtml(pgn: string, config: Record<string, unknown> = {}, text = ''): string {
  const front = fs
    .readFileSync(path.join(TEMPLATES, 'front.html'), 'utf-8')
    .replace(
      '// __USER_CONFIG__',
      `window.USER_CONFIG = ${JSON.stringify({ ...defaultConfig, ...config })};`,
    )
    .replace('__VERSION__', pkg.version)
    .replace('{{Type}}', 'AnkiChess')
    .replace('{{Card}}', 'Card 1')
    .replace('{{text:PGN}}', escapeHtml(pgn))
    .replace(/\{\{#textField\}\}([\s\S]*?)\{\{\/textField\}\}/, (_, inner: string) =>
      text ? inner.replace('{{textField}}', text) : '',
    );
  const css = fs.readFileSync(path.join(TEMPLATES, 'style.css'), 'utf-8');
  return `<style>${css}</style>${front}`;
}

/** The back: the answer marker, the front again and the template's script. */
export function backHtml(pgn: string, config: Record<string, unknown> = {}, text = ''): string {
  const back = fs.readFileSync(path.join(TEMPLATES, 'back.html'), 'utf-8');
  const front = frontHtml(pgn, config, text);
  const [css, ...rest] = front.split('</style>');
  return `${css}</style>${back.replace('{{FrontSide}}', rest.join('</style>'))}`;
}

export interface ShowTiming {
  scriptMs: number;
  mountMs: number | null;
  boardReadyMs: number | null;
  idleMs: number;
  blockingMs: number;
}

export async function openReviewer(page: Page, profile: Profile): Promise<CDPSession> {
  const { cpu, viewport } = PROFILES[profile];
  await page.setViewportSize(viewport);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  if (cpu > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
  await page.goto('/reviewer.html');
  return cdp;
}

export const show = (page: Page, html: string): Promise<ShowTiming> =>
  page.evaluate((h) => (window as any).ankiHarness.show(h), html);

export const press = (page: Page, key: string): Promise<{ handlersMs: number; frameMs: number }> =>
  page.evaluate((k) => (window as any).ankiHarness.press(k), key);

/** Memory and DOM after a garbage collection, and the workers the page keeps. */
export async function pageMetrics(page: Page, cdp: CDPSession) {
  await cdp.send('HeapProfiler.collectGarbage');
  const { metrics } = await cdp.send('Performance.getMetrics');
  const get = (name: string) => metrics.find((m) => m.name === name)?.value ?? 0;
  return {
    heapMB: +(get('JSHeapUsedSize') / 2 ** 20).toFixed(2),
    nodes: get('Nodes'),
    listeners: get('JSEventListeners'),
    workers: page.workers().length,
  };
}

export const median = (values: number[]) => {
  const sorted = values.filter((v) => Number.isFinite(v)).sort((a, b) => a - b);
  if (!sorted.length) return null;
  const mid = Math.floor(sorted.length / 2);
  return +(sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2).toFixed(1);
};

/** Saves a scenario's result: reports/perf/raw/<label>/<name>.json, gathered by the report. */
export function save(name: string, data: unknown) {
  fs.mkdirSync(RAW, { recursive: true });
  fs.writeFileSync(
    path.join(RAW, `${name}.json`),
    JSON.stringify({ name, label: LABEL, data }, null, 2),
  );
}
