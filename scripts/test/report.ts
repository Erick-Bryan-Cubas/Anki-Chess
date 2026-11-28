// One page with every test result and the performance numbers, compared with the
// baseline: reports/summary.md. Usage: tsx scripts/test/report.ts [base label] [head label]
// (default: baseline latest). It reads what the other commands write in reports/:
//   unit/results.json, unit/coverage   npm run test:unit:coverage
//   e2e/junit.xml                      npm run test:web
//   addon/junit.xml, addon/coverage    npm run test:addon:report
//   addon/benchmark-<label>.json       npm run test:addon:perf
//   bundle/bundle-<label>.json         npm run report:bundle
//   perf/raw/<label>/*.json            npm run test:perf
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '../..');
const REPORTS = path.join(ROOT, 'reports');
const [BASE = 'baseline', HEAD = 'latest'] = process.argv.slice(2);

const read = (file: string) => {
  const full = path.join(REPORTS, file);
  return fs.existsSync(full) ? fs.readFileSync(full, 'utf-8') : null;
};
const json = (file: string) => {
  const text = read(file);
  return text ? JSON.parse(text) : null;
};

const lines: string[] = [];
const out = (text = '') => lines.push(text);

const fmt = (v: number | null | undefined, unit = 'ms') =>
  v === null || v === undefined ? '–' : `${Number.isInteger(v) ? v : v.toFixed(1)} ${unit}`.trim();
const delta = (base?: number | null, head?: number | null) => {
  if (base === null || base === undefined || head === null || head === undefined || base === 0)
    return '';
  const pct = ((head - base) / base) * 100;
  return `${pct > 0 ? '+' : ''}${pct.toFixed(0)}%`;
};
const row = (cells: (string | number)[]) => out(`| ${cells.join(' | ')} |`);
const table = (header: string[], rows: (string | number)[][]) => {
  row(header);
  row(header.map(() => '---'));
  rows.forEach(row);
  out();
};

out(`# Relatório de testes e performance`);
out();
out(
  `Comparação: **${BASE}** → **${HEAD}**. Gerado em ${new Date().toISOString().slice(0, 16).replace('T', ' ')} UTC.`,
);
out();

// --- Test results ---
const junit = (file: string) => {
  const text = read(file);
  if (!text) return null;
  const m = text.match(/<testsuites?\b[^>]*\btests="(\d+)"[^>]*>/);
  if (!m) return null;
  const attr = (name: string) => Number(m[0].match(new RegExp(`\\b${name}="(\\d+)"`))?.[1] ?? 0);
  return {
    tests: attr('tests'),
    failures: attr('failures') + attr('errors'),
    skipped: attr('skipped'),
  };
};
const unit = json('unit/results.json');
const unitCov = json('unit/coverage/coverage-summary.json');
const addonCov = json('addon/coverage.json');
const e2e = junit('e2e/junit.xml');
const addon = junit('addon/junit.xml');
out('## Testes');
out();
const status = (failed: number) => (failed ? `❌ ${failed} falhas` : '✅');
table(
  ['Suíte', 'Testes', 'Falhas', 'Ignorados', 'Cobertura', 'Situação'],
  [
    unit
      ? [
          'Unitários do card (Vitest)',
          unit.numTotalTests,
          unit.numFailedTests,
          unit.numPendingTests + unit.numTodoTests,
          unitCov ? `${unitCov.total.lines.pct}% das linhas` : '–',
          status(unit.numFailedTests),
        ]
      : ['Unitários do card (Vitest)', '–', '–', '–', '–', 'não rodou'],
    addon
      ? [
          'Unitários do add-on (pytest)',
          addon.tests,
          addon.failures,
          addon.skipped,
          addonCov ? `${addonCov.totals.percent_covered.toFixed(1)}% das linhas` : '–',
          status(addon.failures),
        ]
      : ['Unitários do add-on (pytest)', '–', '–', '–', '–', 'não rodou'],
    e2e
      ? [
          'End-to-end do card (Playwright)',
          e2e.tests,
          e2e.failures,
          e2e.skipped,
          '–',
          status(e2e.failures),
        ]
      : ['End-to-end do card (Playwright)', '–', '–', '–', '–', 'não rodou'],
  ],
);

// --- Bundle ---
const bundle = (label: string) => json(`bundle/bundle-${label}.json`);
const [bb, bh] = [bundle(BASE), bundle(HEAD)];
if (bb || bh) {
  out('## Tamanho do card');
  out();
  const kb = (b?: number) => (b === undefined ? undefined : +(b / 1024).toFixed(1));
  const fileSize = (r: any, prefix: string) => r?.files.find((f: any) => f.name.startsWith(prefix));
  const media = (r: any) => r?.files.reduce((sum: number, f: any) => sum + f.bytes, 0);
  const sizes: [string, number | undefined, number | undefined][] = [
    ['Script do card', kb(bb?.script.bytes), kb(bh?.script.bytes)],
    ['Script do card (gzip)', kb(bb?.script.gzipBytes), kb(bh?.script.gzipBytes)],
    [
      'Imagens e sons embutidos no script',
      kb(bb?.script.inlinedBytes),
      kb(bh?.script.inlinedBytes),
    ],
    [
      'Stockfish (asm.js)',
      kb(fileSize(bb, '_stockfish')?.bytes),
      kb(fileSize(bh, '_stockfish')?.bytes),
    ],
    ['Toda a mídia do card', kb(media(bb)), kb(media(bh))],
  ];
  table(
    ['Arquivo', BASE, HEAD, 'Δ'],
    sizes.map(([name, b, h]) => [name, fmt(b, 'KB'), fmt(h, 'KB'), delta(b, h)]),
  );
  if (bh?.overBudget?.length) out(`> Acima do orçamento: ${bh.overBudget.join('; ')}\n`);
}

// --- Card performance ---
const perf = (label: string) => {
  const dir = path.join(REPORTS, 'perf/raw', label);
  if (!fs.existsSync(dir)) return {};
  return Object.fromEntries(
    fs.readdirSync(dir).map((f) => {
      const r = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf-8'));
      return [r.name, r.data];
    }),
  );
};
const [pb, ph] = [perf(BASE), perf(HEAD)] as Record<string, any>[];
const cmp = (label: string, b?: number | null, h?: number | null, unit = 'ms') => [
  label,
  fmt(b, unit),
  fmt(h, unit),
  delta(b, h),
];
if (Object.keys(pb).length || Object.keys(ph).length) {
  out('## Performance do card');
  out();
  out(
    'Build de produção num revisor que imita o do Anki desktop: uma página por sessão, e o script do card roda de novo a cada lado de cada cartão. Medianas de várias execuções. *desktop*: CPU sem limite; *mobile*: CPU 4x mais lenta (celular intermediário).',
  );
  out();
  for (const profile of ['desktop', 'mobile']) {
    const b = pb[`cards-${profile}`];
    const h = ph[`cards-${profile}`];
    if (!b && !h) continue;
    out(`### Abrir cartões (${profile})`);
    out();
    const rows: (string | number)[][] = [];
    for (const [side, name] of [
      ['firstFront', 'Frente do 1º cartão'],
      ['firstBack', 'Verso do 1º cartão'],
      ['nextFront', 'Frente do cartão seguinte'],
      ['nextBack', 'Verso do cartão seguinte'],
    ]) {
      rows.push(cmp(`${name}: tabuleiro pronto`, b?.[side]?.boardReadyMs, h?.[side]?.boardReadyMs));
      rows.push(cmp(`${name}: página livre`, b?.[side]?.idleMs, h?.[side]?.idleMs));
      rows.push(cmp(`${name}: bloqueio (>50 ms)`, b?.[side]?.blockingMs, h?.[side]?.blockingMs));
    }
    rows.push(
      cmp('Carregar e rodar o script (por lado)', b?.nextFront?.scriptMs, h?.nextFront?.scriptMs),
    );
    table(['Medida', BASE, HEAD, 'Δ'], rows);

    const eb = pb[`engine-${profile}`];
    const eh = ph[`engine-${profile}`];
    const gb = pb[`big-${profile}`];
    const gh = ph[`big-${profile}`];
    out(`### Stockfish e partida grande (${profile})`);
    out();
    table(
      ['Medida', BASE, HEAD, 'Δ'],
      [
        cmp('Iniciar o Stockfish', eb?.bootMs, eh?.bootMs),
        cmp('1ª linha da análise, 1º cartão', eb?.firstCardFirstLineMs, eh?.firstCardFirstLineMs),
        cmp(
          '1ª linha da análise, cartão seguinte',
          eb?.nextCardFirstLineMs,
          eh?.nextCardFirstLineMs,
        ),
        cmp(
          'Workers do Stockfish após 2 cartões',
          eb?.workersAfterTwoCards,
          eh?.workersAfterTwoCards,
          '',
        ),
        cmp('Verso da partida analisada: página livre', gb?.back?.idleMs, gh?.back?.idleMs),
        cmp('Próximo lance (→) até o quadro seguinte', gb?.nextMoveMs, gh?.nextMoveMs),
      ],
    );
  }
  const sb = pb['session-desktop'];
  const sh = ph['session-desktop'];
  if (sb || sh) {
    const cards = sh?.cards ?? sb?.cards;
    out(`### Sessão de revisão de ${cards} cartões (desktop)`);
    out();
    const sample = (s: any, index: 'first' | 'last') =>
      index === 'first' ? s?.samples[0] : s?.samples[s.samples.length - 1];
    table(
      ['Medida', BASE, HEAD, 'Δ'],
      [
        cmp('Frente, primeiros 5 cartões', sb?.firstCards.front, sh?.firstCards.front),
        cmp(`Frente, últimos 5 cartões`, sb?.lastCards.front, sh?.lastCards.front),
        cmp('Verso, primeiros 5 cartões', sb?.firstCards.back, sh?.firstCards.back),
        cmp('Verso, últimos 5 cartões', sb?.lastCards.back, sh?.lastCards.back),
        cmp('Tecla →, primeiros 5 cartões', sb?.firstCards.key, sh?.firstCards.key),
        cmp('Tecla →, últimos 5 cartões', sb?.lastCards.key, sh?.lastCards.key),
        cmp(
          'Tratadores da tecla →, últimos 5 cartões',
          sb?.lastCards.keyHandlers,
          sh?.lastCards.keyHandlers,
        ),
        cmp(
          'Memória JS após o 1º cartão',
          sample(sb, 'first')?.heapMB,
          sample(sh, 'first')?.heapMB,
          'MB',
        ),
        cmp(
          `Memória JS após o ${cards}º cartão`,
          sample(sb, 'last')?.heapMB,
          sample(sh, 'last')?.heapMB,
          'MB',
        ),
        cmp(
          `Listeners de eventos após o ${cards}º cartão`,
          sample(sb, 'last')?.listeners,
          sample(sh, 'last')?.listeners,
          '',
        ),
        cmp(
          `Nós do DOM após o ${cards}º cartão`,
          sample(sb, 'last')?.nodes,
          sample(sh, 'last')?.nodes,
          '',
        ),
        cmp(
          `Workers do Stockfish após o ${cards}º cartão`,
          sample(sb, 'last')?.workers,
          sample(sh, 'last')?.workers,
          '',
        ),
      ],
    );
  }
}

// --- Add-on ---
const bench = (label: string) => {
  const r = json(`addon/benchmark-${label}.json`);
  return Object.fromEntries((r?.benchmarks ?? []).map((b: any) => [b.name, b.stats.median * 1000]));
};
const [ab, ah] = [bench(BASE), bench(HEAD)];
const names: Record<string, string> = {
  test_statuses_of_a_study: 'Status dos 64 capítulos de um estudo (aba Estudos)',
  test_update_of_an_imported_study: 'Atualizar um estudo já importado (64 capítulos)',
  test_split_of_a_study: 'Separar o PGN do estudo em capítulos',
};
if (Object.keys(ab).length || Object.keys(ah).length) {
  out('## Performance do add-on');
  out();
  out(
    'Coleção real do Anki (pacote `anki`) com 20 mil notas de xadrez e 5 mil outras. Medianas do pytest-benchmark.',
  );
  out();
  const all = [...new Set([...Object.keys(ab), ...Object.keys(ah)])];
  table(
    ['Operação', BASE, HEAD, 'Δ'],
    all.map((n) => cmp(names[n] ?? n, ab[n], ah[n])),
  );
}

fs.writeFileSync(path.join(REPORTS, 'summary.md'), lines.join('\n'));
console.log(lines.join('\n'));
console.log(`\nWritten to ${path.join(REPORTS, 'summary.md')}`);
