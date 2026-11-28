// Performance of the card in a review session, on the production build (npm run test:perf).
// Each scenario saves its numbers to reports/perf/raw/<PERF_LABEL>; scripts/perf/report.ts
// compares them with the baseline.
import { test, expect, type Page } from '@playwright/test';
import {
  PGNS,
  PROFILES,
  RUNS,
  SESSION_CARDS,
  backHtml,
  frontHtml,
  median,
  openReviewer,
  pageMetrics,
  press,
  save,
  show,
  type Profile,
  type ShowTiming,
} from './lib';

const profiles = Object.keys(PROFILES) as Profile[];
const STOCKFISH_ON = '#buttons-container [aria-label="Turn Stockfish On"]';

const summarize = (timings: ShowTiming[]) => ({
  scriptMs: median(timings.map((t) => t.scriptMs)),
  mountMs: median(timings.map((t) => t.mountMs ?? NaN)),
  boardReadyMs: median(timings.map((t) => t.boardReadyMs ?? NaN)),
  idleMs: median(timings.map((t) => t.idleMs)),
  blockingMs: median(timings.map((t) => t.blockingMs)),
});

/**
 * Turns Stockfish on from the back's toolbar; ms until its first line shows in this card.
 * The line is looked for in the card's DOM, not by a mark: the engine of a card shown
 * before may still be running, and its marks would count for this one.
 */
async function analyse(page: Page) {
  await expect(page.locator(STOCKFISH_ON)).toBeVisible();
  const clicked = await page.evaluate((selector) => {
    const time = performance.now();
    (document.querySelector(selector) as HTMLButtonElement).click();
    return time;
  }, STOCKFISH_ON);
  const firstLine = await page.evaluate(
    () =>
      new Promise<number | null>((resolve) => {
        const start = performance.now();
        const check = () => {
          const moves = document.querySelector('#analysis-container .line:not(.dummy-line) .moves');
          if (moves?.textContent?.trim()) return resolve(performance.now());
          if (performance.now() - start > 30000) return resolve(null);
          setTimeout(check, 5);
        };
        check();
      }),
  );
  expect(firstLine, 'Stockfish showed no line').not.toBeNull();
  const boot = await page.evaluate((since) => {
    const h = (window as any).ankiHarness;
    const start = h.markTime('engine-boot', since);
    const ready = h.markTime('engine-ready', since);
    return start !== null && ready !== null ? ready - start : null;
  }, clicked);
  return { firstLineMs: firstLine! - clicked, bootMs: boot };
}

for (const profile of profiles) {
  test.describe(`${profile} (CPU ${PROFILES[profile].cpu}x)`, () => {
    test(`first and next card`, async ({ browser }) => {
      const sides = { firstFront: [], firstBack: [], nextFront: [], nextBack: [] } as Record<
        string,
        ShowTiming[]
      >;
      for (let run = 0; run < RUNS; run++) {
        const context = await browser.newContext();
        const page = await context.newPage();
        await openReviewer(page, profile);
        sides.firstFront.push(await show(page, frontHtml(PGNS.puzzle)));
        sides.firstBack.push(await show(page, backHtml(PGNS.puzzle)));
        sides.nextFront.push(await show(page, frontHtml(PGNS.chesscom)));
        sides.nextBack.push(await show(page, backHtml(PGNS.chesscom)));
        await context.close();
      }
      const result = Object.fromEntries(
        Object.entries(sides).map(([side, t]) => [side, summarize(t)]),
      );
      save(`cards-${profile}`, result);
      for (const side of Object.values(result)) expect(side.boardReadyMs).not.toBeNull();
    });

    test(`Stockfish on the back, two cards in a row`, async ({ browser }) => {
      const first: number[] = [];
      const second: number[] = [];
      const boot: number[] = [];
      let workers = 0;
      for (let run = 0; run < Math.min(RUNS, 3); run++) {
        const context = await browser.newContext();
        const page = await context.newPage();
        await openReviewer(page, profile);
        await show(page, frontHtml(PGNS.puzzle));
        await show(page, backHtml(PGNS.puzzle));
        const a = await analyse(page);
        first.push(a.firstLineMs);
        if (a.bootMs !== null) boot.push(a.bootMs);
        await show(page, frontHtml(PGNS.chesscom));
        await show(page, backHtml(PGNS.chesscom));
        second.push((await analyse(page)).firstLineMs);
        workers = Math.max(workers, page.workers().length);
        await context.close();
      }
      save(`engine-${profile}`, {
        bootMs: median(boot),
        firstCardFirstLineMs: median(first),
        nextCardFirstLineMs: median(second),
        workersAfterTwoCards: workers,
      });
    });

    test(`back of a big analysed game`, async ({ browser }) => {
      const backs: ShowTiming[] = [];
      const moves: number[] = [];
      for (let run = 0; run < RUNS; run++) {
        const context = await browser.newContext();
        const page = await context.newPage();
        await openReviewer(page, profile);
        await show(page, frontHtml(PGNS.big));
        backs.push(await show(page, backHtml(PGNS.big)));
        for (let i = 0; i < 20; i++) moves.push((await press(page, 'ArrowRight')).frameMs);
        await context.close();
      }
      save(`big-${profile}`, { back: summarize(backs), nextMoveMs: median(moves) });
    });
  });
}

test(`a review session of ${SESSION_CARDS} cards (desktop)`, async ({ page }) => {
  test.setTimeout(15 * 60_000);
  const cdp = await openReviewer(page, 'desktop');
  const pgns = [PGNS.puzzle, PGNS.chesscom, PGNS.big];
  const samples: Array<Record<string, number>> = [];
  const perCard: Array<{
    card: number;
    front: number;
    back: number;
    key: number;
    keyHandlers: number;
  }> = [];

  for (let card = 1; card <= SESSION_CARDS; card++) {
    const pgn = pgns[card % pgns.length];
    const front = await show(page, frontHtml(pgn));
    const back = await show(page, backHtml(pgn));
    const keys = [];
    for (let i = 0; i < 3; i++) keys.push(await press(page, 'ArrowRight'));
    // Some cards are analysed, as a student checks a move now and then
    if (card % 5 === 0) await analyse(page);
    perCard.push({
      card,
      front: front.idleMs,
      back: back.idleMs,
      key: median(keys.map((k) => k.frameMs))!,
      keyHandlers: median(keys.map((k) => k.handlersMs))!,
    });
    if (card === 1 || card % 10 === 0) samples.push({ card, ...(await pageMetrics(page, cdp)) });
  }

  const window = (from: number, to: number) =>
    perCard.filter((c) => c.card >= from && c.card <= to);
  const first = window(1, 5);
  const last = window(SESSION_CARDS - 4, SESSION_CARDS);
  const avg = (rows: typeof perCard, key: keyof (typeof perCard)[number]) =>
    median(rows.map((r) => r[key]));
  save('session-desktop', {
    cards: SESSION_CARDS,
    samples,
    firstCards: {
      front: avg(first, 'front'),
      back: avg(first, 'back'),
      key: avg(first, 'key'),
      keyHandlers: avg(first, 'keyHandlers'),
    },
    lastCards: {
      front: avg(last, 'front'),
      back: avg(last, 'back'),
      key: avg(last, 'key'),
      keyHandlers: avg(last, 'keyHandlers'),
    },
    perCard,
  });

  // The cards shown before leave nothing behind (in 1.7.1, 40 cards left 4 000 listeners,
  // 190 000 DOM nodes, 180 MB and 8 Stockfish workers)
  const [start, end] = [samples[0], samples[samples.length - 1]];
  expect(end.workers, 'one Stockfish for the session').toBeLessThanOrEqual(1);
  expect(end.listeners - start.listeners, 'listeners left by the cards before').toBeLessThan(50);
  expect(end.nodes, 'DOM nodes kept by the cards before').toBeLessThan(start.nodes * 2);
  expect(end.heapMB - start.heapMB, 'memory kept by the cards before (MB)').toBeLessThan(20);
});
