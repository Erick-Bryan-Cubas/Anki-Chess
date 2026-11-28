import { test, expect, type Page } from '@playwright/test';
import { puzzlePgn } from '../fixtures/playerBars';

test.skip(({ browserName }) => browserName !== 'chromium', 'Card tests of the logic only need Chromium');

async function load(page: Page, config: Record<string, unknown> = {}, boardMode = 'Puzzle') {
  await page.addInitScript(
    ({ pgn, config, boardMode }) => {
      (window as any).USER_CONFIG = { timer: 0, ...config };
      (window as any).DEV_OVERRIDES = { boardMode, pgn };
    },
    { pgn: puzzlePgn, config, boardMode },
  );
  await page.goto('/');
  await expect.poll(() => page.evaluate(() => !!(window as any).gameStore?.cg)).toBe(true);
}

test('shows each player and their material next to their side', async ({ page }) => {
  await load(page);
  // Black plays, so black is at the bottom and white at the top
  const top = page.locator('.player-bar.top');
  const bottom = page.locator('.player-bar.bottom');

  await expect(top).toHaveAttribute('data-color', 'w');
  await expect(top.locator('.name')).toHaveText('NN');
  await expect(top.locator('.elo')).toHaveCount(0);
  await expect(top.locator('.piece[data-role="p"]')).toHaveCount(3);
  await expect(top.locator('.score')).toHaveText('+3');

  await expect(bottom).toHaveAttribute('data-color', 'b');
  await expect(bottom.locator('.title')).toHaveText('GM');
  await expect(bottom.locator('.name')).toHaveText('Petrosian, Tigran V');
  await expect(bottom.locator('.elo')).toHaveText('2600');
  await expect(bottom.locator('.piece')).toHaveCount(0);
  await expect(bottom.locator('.score')).toHaveCount(0);

  // The result would give the puzzle away
  await expect(page.locator('.player-bar .result')).toHaveCount(0);

  // 40... Rxg2+ 41. Kxg2: white is a rook and two pawns up, and the puzzle is solved
  await page.evaluate(() => (window as any).gameStore.cg.move('c2', 'g2'));
  await expect(top.locator('.score')).toHaveText('+7');
  await expect(top.locator('.piece')).toHaveCount(3);
  await expect(top.locator('.piece[data-role="r"]')).toHaveCount(1);
  await expect(bottom.locator('.result')).toHaveText('1');
  await expect(top.locator('.result')).toHaveText('0');
});

test('shows the result on the back', async ({ page }) => {
  await load(page, {}, 'Viewer');
  await expect(page.locator('.player-bar[data-color="b"] .result')).toHaveText('1');
  await expect(page.locator('.player-bar[data-color="w"] .result')).toHaveText('0');
});

test('the bars sit above and below the board, inside the screen', async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 700 });
  await load(page, { boardSize: 1000 });

  await expect(async () => {
    const board = (await page.locator('.board-wrapper').boundingBox())!;
    const top = (await page.locator('.player-bar.top').boundingBox())!;
    const bottom = (await page.locator('.player-bar.bottom').boundingBox())!;
    expect(Math.round(top.y + top.height)).toBe(Math.round(board.y));
    expect(Math.round(bottom.y)).toBe(Math.round(board.y + board.height));
    expect(Math.round(top.width)).toBe(Math.round(board.width));
    expect(bottom.y + bottom.height).toBeLessThanOrEqual(700);
    expect(Math.round(board.width)).toBe(Math.round(board.height));
  }).toPass();
});

test('the board stays centred on a phone in portrait', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await load(page);

  await expect(async () => {
    const board = (await page.locator('.board-wrapper').boundingBox())!;
    expect(Math.round(board.width)).toBe(374);
    expect(Math.round(board.x)).toBe(8);
  }).toPass();
});

test('can be turned off', async ({ page }) => {
  await load(page, { playerBars: false });
  await expect(page.locator('.board-wrapper')).toBeVisible();
  await expect(page.locator('.player-bar')).toHaveCount(0);
});
