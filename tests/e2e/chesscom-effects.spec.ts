import { test, expect, type Page } from '@playwright/test';
import { reviewPgn } from '../fixtures/chesscomReview';

test.skip(({ browserName }) => browserName !== 'chromium', 'Card tests of the logic only need Chromium');

async function load(page: Page, boardMode: string) {
  await page.addInitScript(
    ({ pgn, boardMode }) => {
      (window as any).USER_CONFIG = { timer: 0 };
      (window as any).DEV_OVERRIDES = { boardMode, pgn };
    },
    { pgn: reviewPgn, boardMode },
  );
  await page.goto('/');
  await expect.poll(() => page.evaluate(() => !!(window as any).gameStore?.cg)).toBe(true);
  expect(await page.evaluate(() => (window as any).gameStore.parseError)).toBeNull();
}

// Squares with a badge (over the pieces) and with a tint (under them)
const marks = (page: Page) =>
  page.evaluate(() => {
    const shapes: any[] = (window as any).gameStore.systemShapes;
    const effects = shapes.filter((s) => s.customSvg && !s.dest);
    return {
      badges: effects.filter((s) => !s.below).map((s) => s.orig),
      tints: effects.filter((s) => s.below).map((s) => s.orig),
    };
  });

test('shows the marks of the current move in the viewer', async ({ page }) => {
  await load(page, 'Viewer');
  await page.evaluate(() => {
    const store = (window as any).gameStore;
    store.next(); // 21. c3
    store.next(); // 21... Qxa4?
  });
  await expect.poll(() => marks(page)).toEqual({ badges: ['a4'], tints: ['a4'] });

  // After 28. Qxg7#: the winner and the mated king, without tint
  await page.evaluate(() => {
    const store = (window as any).gameStore;
    while (store.hasNext) store.next();
  });
  await expect.poll(() => marks(page)).toEqual({ badges: ['g1', 'g8'], tints: [] });
});

test('shows only the marks of your own moves in a puzzle', async ({ page }) => {
  await load(page, 'Puzzle');
  const play = async (orig: string, dest: string, reply: RegExp) => {
    await page.evaluate(([o, d]) => (window as any).gameStore.cg.move(o, d), [orig, dest]);
    await expect
      .poll(() => page.evaluate(() => (window as any).gameStore.currentMove?.san ?? ''))
      .toMatch(reply);
  };

  await play('c2', 'c3', /^Qxa4$/); // 21... Qxa4? is not marked: it would hint at the tactic
  expect(await marks(page)).toEqual({ badges: [], tints: [] });

  await play('f2', 'g3', /^b5$/);
  await play('d4', 'd5', /^cxd5$/);
  // 24. Bd4! stays marked after the reply (24... f6? or the variation 24... g6)
  await play('e3', 'd4', /^[fg]6$/);
  await expect.poll(() => marks(page)).toEqual({ badges: ['d4'], tints: [] });
});
