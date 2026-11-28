// Sizes of the card's media (dist-anki/collection.media) and what the card's script is
// made of, with the size budgets: reports/bundle/bundle-<PERF_LABEL>.json.
// --check fails when a budget is exceeded (the CI's guard against regressions).
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(import.meta.dirname, '../..');
// --build: build the card media first, with the treemap (reports/bundle/treemap.html)
if (process.argv.includes('--build')) {
  const build = spawnSync('npx vite build --config vite.config.anki.ts', {
    cwd: ROOT,
    shell: true,
    stdio: 'inherit',
    env: { ...process.env, ANALYZE: '1' },
  });
  if (build.status !== 0) process.exit(build.status ?? 1);
}
const MEDIA = path.join(ROOT, 'dist-anki/collection.media');
const OUT = path.join(ROOT, 'reports/bundle');
const LABEL = process.env.PERF_LABEL ?? 'latest';
const pkg = JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf-8'));
const SCRIPT = `_ankiChessFork${pkg.version}.js`;

// The card's script runs again on each side of each card (Anki desktop): it must not grow.
// Two thirds of it are the piece themes inlined as images; a build without them opened
// cards no faster (docs/perf/RELATORIO.md), so they stay, and the budget is today's size
// with a margin: a jump past it is a dependency or asset to look at.
export const BUDGETS = {
  scriptBytes: 1536 * 1024,
  scriptGzipBytes: 950 * 1024,
};

if (!fs.existsSync(path.join(MEDIA, SCRIPT))) {
  console.error(`Missing ${SCRIPT}: run npm run build:anki-media first.`);
  process.exit(1);
}

const files = fs
  .readdirSync(MEDIA)
  .filter((name) => fs.statSync(path.join(MEDIA, name)).isFile())
  .map((name) => {
    const data = fs.readFileSync(path.join(MEDIA, name));
    return { name, bytes: data.length, gzipBytes: zlib.gzipSync(data, { level: 9 }).length };
  })
  .sort((a, b) => b.bytes - a.bytes);

// Images and sounds inlined in the script as data: URIs, by type
const source = fs.readFileSync(path.join(MEDIA, SCRIPT), 'utf-8');
const inlined: Record<string, { count: number; bytes: number }> = {};
for (const match of source.matchAll(/data:([a-z0-9+./-]+);base64,[A-Za-z0-9+/=]+/g)) {
  const entry = (inlined[match[1]] ??= { count: 0, bytes: 0 });
  entry.count += 1;
  entry.bytes += match[0].length;
}
const script = files.find((f) => f.name === SCRIPT)!;
const inlinedBytes = Object.values(inlined).reduce((sum, e) => sum + e.bytes, 0);

const report = {
  label: LABEL,
  version: pkg.version,
  script: {
    ...script,
    inlinedBytes,
    inlinedShare: +(inlinedBytes / script.bytes).toFixed(3),
    inlined,
  },
  files,
  budgets: BUDGETS,
  overBudget: [
    script.bytes > BUDGETS.scriptBytes && `script ${script.bytes} B > ${BUDGETS.scriptBytes} B`,
    script.gzipBytes > BUDGETS.scriptGzipBytes &&
      `script gzip ${script.gzipBytes} B > ${BUDGETS.scriptGzipBytes} B`,
  ].filter(Boolean),
};

fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, `bundle-${LABEL}.json`), JSON.stringify(report, null, 2));

const kb = (b: number) => `${(b / 1024).toFixed(1)} KB`;
console.log(`Card media (${LABEL}):`);
for (const f of files)
  console.log(
    `  ${f.name.padEnd(36)} ${kb(f.bytes).padStart(10)}  gzip ${kb(f.gzipBytes).padStart(10)}`,
  );
console.log(
  `Inlined in ${SCRIPT}: ${kb(inlinedBytes)} (${(report.script.inlinedShare * 100).toFixed(0)}%)`,
);
for (const [type, e] of Object.entries(inlined))
  console.log(`  ${type.padEnd(14)} ${String(e.count).padStart(3)} × → ${kb(e.bytes)}`);
if (report.overBudget.length) {
  console.log(`Over budget: ${report.overBudget.join('; ')}`);
  if (process.argv.includes('--check')) process.exit(1);
} else console.log('Within budget.');
