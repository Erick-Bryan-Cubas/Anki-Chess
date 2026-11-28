import { test, expect, type Page } from '@playwright/test';
import { startFen, studyPgn } from '../fixtures/pgnExport';

test.skip(({ browserName }) => browserName !== 'chromium', 'Card tests of the logic only need Chromium');

// The back of a card, with the copy and pycmd captured
async function loadViewer(page: Page, withAddon: boolean) {
  await page.addInitScript(
    ({ pgn, withAddon }) => {
      localStorage.setItem('svelte-render-scan-enabled', 'false');
      (window as any).USER_CONFIG = { timer: 0 };
      (window as any).DEV_OVERRIDES = { boardMode: 'Viewer', pgn };
      const execCommand = document.execCommand.bind(document);
      document.execCommand = (command: string, ...args: any[]) => {
        if (command !== 'copy') return execCommand(command, ...args);
        (window as any).copied = (document.activeElement as HTMLTextAreaElement).value;
        return true;
      };
      if (withAddon) {
        (window as any).ANKI_CHESS_IMPORTER = 1;
        (window as any).pycmd = (message: string) => ((window as any).sent ??= []).push(message);
      }
    },
    { pgn: studyPgn, withAddon },
  );
  await page.goto('/');
  await expect.poll(() => page.evaluate(() => !!(window as any).gameStore?.cg)).toBe(true);
}

const openMenu = (page: Page) => page.locator('.export .trigger').click();

test('copies the PGN with the moves played on the back', async ({ page }) => {
  await loadViewer(page, false);
  await page.evaluate(() => (window as any).gameStore.reset());
  await page.evaluate(() => (window as any).gameStore.cg.move('d7', 'd5'));
  await expect.poll(() => page.evaluate(() => (window as any).gameStore.currentMove?.san)).toBe('d5');

  await openMenu(page);
  // Only Anki desktop with the add-on can open the Add window
  await expect(page.getByText('New card with this PGN')).toHaveCount(0);
  await page.getByText('Copy PGN', { exact: true }).click();
  const whole = await page.evaluate(() => (window as any).copied as string);
  expect(whole).toContain('2... d6) (1... d5) 2. Nf3');
  expect(whole).toMatch(/\[AnkiChessId "analysis\//);

  await openMenu(page);
  await page.getByText('Copy PGN from this position').click();
  const fromHere = await page.evaluate(() => (window as any).copied as string);
  const fen = await page.evaluate(() => (window as any).gameStore.fen as string);
  expect(fromHere).toContain(`[FEN "${fen}"]`);
  expect(fromHere).toMatch(/\[AnkiChessId "analysis\//);
});

test('sends the PGN of Copy PGN to the add-on for a new card', async ({ page }) => {
  await loadViewer(page, true);
  // At the end of a line added on the back, wherever the board is
  await page.evaluate(() => (window as any).gameStore.reset());
  await page.evaluate(() => (window as any).gameStore.cg.move('d7', 'd5'));
  await expect.poll(() => page.evaluate(() => (window as any).gameStore.currentMove?.san)).toBe('d5');

  await openMenu(page);
  await page.getByText('Copy PGN', { exact: true }).click();
  const copied = await page.evaluate(() => (window as any).copied as string);

  await openMenu(page);
  await page.getByText('New card with this PGN').click();
  const sent = await page.evaluate(() =>
    ((window as any).sent as string[]).filter((m) => m.startsWith('ankiChessImporter:newNote:')),
  );
  expect(sent).toHaveLength(1);
  const payload = JSON.parse(sent[0].slice('ankiChessImporter:newNote:'.length));
  expect(payload.pgn).toBe(copied);
  expect(payload.pgn).toContain(`[FEN "${startFen}"]`);
  expect(payload.pgn).toContain('{ Intro } 1... e5 $1');
  expect(payload.pgn).toContain('(1... d5) 2. Nf3 Nc6 3. Bb5 0-1');
});
