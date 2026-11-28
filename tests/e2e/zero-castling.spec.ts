import { test, expect } from '@playwright/test';
import { zeroCastlePgn } from '../fixtures/zeroCastling';

test.skip(({ browserName }) => browserName !== 'chromium', 'Card tests of the logic only need Chromium');

test('loads a PGN with zero castling (0-0, 0-0-0)', async ({ page }) => {
  await page.addInitScript(
    ({ mockPgn }) => {
      (window as any).DEV_OVERRIDES = { boardMode: 'Viewer', pgn: mockPgn };
    },
    { mockPgn: zeroCastlePgn },
  );

  await page.goto('/', { waitUntil: 'commit' });

  await expect(async () => {
    const result = await page.evaluate(() => {
      const store = (window as any).gameStore;
      const moves = store.rootGame.moves;
      return {
        parseError: store.parseError,
        count: moves.length,
        whiteCastle: moves[6].san,
        blackCastle: moves[15].san,
      };
    });
    expect(result.parseError).toBeNull();
    expect(result.count).toBe(16);
    expect(result.whiteCastle).toBe('O-O');
    expect(result.blackCastle).toBe('O-O-O');
  }).toPass();
});
