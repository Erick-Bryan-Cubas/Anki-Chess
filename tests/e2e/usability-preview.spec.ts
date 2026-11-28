import { expect, test, type Page } from '@playwright/test';
import type { Key } from '@lichess-org/chessground/types';
import type { GameStore } from '../../src/stores/gameStore.svelte';

test.skip(({ browserName }) => browserName !== 'chromium', 'Anki Desktop also uses Chromium');

const previewPath = '/prototypes/usabilidade/';
type PreviewWindow = Window & { gameStore: GameStore };

async function loadPreview(page: Page) {
  await page.goto(previewPath);
  await expect(page.locator('#board piece').first()).toBeVisible();
}

async function move(page: Page, from: Key, to: Key) {
  await page.evaluate(([orig, dest]) => {
    (window as PreviewWindow).gameStore.cg?.move(orig, dest);
  }, [from, to] as const);
}

async function firstCorrectMove(page: Page) {
  await move(page, 'f5', 'd3');
  await expect.poll(() => page.evaluate(() => (window as PreviewWindow).gameStore.currentMove?.san)).toBe('Qe3');
}

test('shows the real card from the screenshot and compares the layouts', async ({ page }) => {
  await page.setViewportSize({ width: 1186, height: 796 });
  await loadPreview(page);
  await expect(page.getByRole('heading', { name: 'Exercício - Jogam as pretas e ganham' })).toBeVisible();
  expect(await page.evaluate(() => (window as PreviewWindow).gameStore.orientation)).toBe('black');
  expect(await page.evaluate(() => (window as PreviewWindow).gameStore.fen.split(' ')[0]))
    .toBe('3r2k1/pp2ppbp/2n3p1/qr3b2/5B2/2N2N1P/PP2QPP1/2R2RK1');

  const board = page.locator('.board-wrapper');
  const direct = (await board.boundingBox())!;
  const panel = (await page.locator('#commentBox').boundingBox())!;
  expect(panel.x + panel.width).toBeLessThan(direct.x);
  await page.getByRole('button', { name: 'Tabuleiro em foco' }).click();
  await expect.poll(async () => (await page.locator('#commentBox').boundingBox())!.y)
    .toBeGreaterThan((await board.boundingBox())!.y);
  await page.getByRole('button', { name: 'Atual', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Tentativa' })).toHaveCount(0);
});

test('counts errors over the whole puzzle and marks a retry when the limit is exceeded', async ({ page }) => {
  await loadPreview(page);
  await move(page, 'a5', 'a4');
  await expect(page.getByTestId('review-errors')).toHaveText('1/1');
  await expect(page.getByRole('status')).toContainText('Lance incorreto');
  await expect.poll(() => page.evaluate(() => (window as PreviewWindow).gameStore.isRefuting)).toBe(false);
  await firstCorrectMove(page);
  await expect(page.getByTestId('review-errors')).toHaveText('1/1');
  await move(page, 'h7', 'h6');
  await expect(page.getByRole('status')).toContainText('Limite excedido');
  await expect(page.getByTestId('review-errors')).toHaveText('2/1');
  await expect.poll(() => page.evaluate(() => (window as PreviewWindow).gameStore.isPuzzleComplete)).toBe(true);
});

test('keeps the board and the amber assisted result when revealing the answer', async ({ page }) => {
  await page.setViewportSize({ width: 1186, height: 796 });
  await loadPreview(page);
  await page.locator('#hint-button').click();
  await firstCorrectMove(page);
  await move(page, 'd3', 'f1');
  await expect(page.getByRole('status')).toContainText('Com ajuda');
  await expect(page.locator('.board-wrapper')).toHaveCSS('--border-color', '#d6a350');
  const front = (await page.locator('.board-wrapper').boundingBox())!;
  await page.getByRole('button', { name: 'Mostrar resposta' }).click();
  await expect(page.locator('#pgnViewer')).toBeVisible();
  await expect(page.getByRole('status')).toContainText('Com ajuda');
  const back = (await page.locator('.board-wrapper').boundingBox())!;
  for (const side of ['x', 'y', 'width', 'height'] as const) {
    expect(Math.abs(front[side] - back[side])).toBeLessThan(1);
  }
});

test('opens both toolbar actions, applies a template limit and creates a theme on the real board', async ({ page }) => {
  await loadPreview(page);
  await page.getByText('AnkiChess', { exact: true }).click();
  await page.getByRole('button', { name: 'Abrir importador' }).click();
  const importer = page.getByRole('dialog', { name: 'Importador AnkiChess' });
  await expect(importer.getByRole('img', { name: /Tela inicial de Estudos/ })).toBeVisible();
  for (const [view, filename] of [['Capítulos carregados', 'capitulos'], ['Puzzles', 'puzzles'], ['Partidas', 'partidas']]) {
    await importer.getByRole('button', { name: view, exact: true }).click();
    await expect(importer.getByRole('img')).toHaveAttribute('src', new RegExp(`/${filename}\\.png`));
    await expect.poll(() => importer.getByRole('img').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  }
  await page.keyboard.press('Escape');

  await page.getByText('AnkiChess', { exact: true }).click();
  await page.getByRole('button', { name: 'Gerenciar modelos' }).click();
  const templates = page.getByRole('dialog', { name: 'Gerenciar modelos' });
  const manager = templates.frameLocator('iframe');
  await expect(manager.getByRole('heading', { name: 'Modelos de cartão', exact: true })).toBeVisible();
  await manager.getByRole('button', { name: 'AnkiChess', exact: false }).click();
  await manager.getByText('AnkiChess — Repertório', { exact: true }).click();
  await expect(manager.getByRole('button', { name: /Brancas/ })).toBeVisible();
  await manager.getByRole('button', { name: /AnkiChess — Repertório/ }).click();
  await manager.getByText('AnkiChess', { exact: true }).click();
  await manager.getByRole('button', { name: 'Tabuleiro', exact: true }).click();
  await expect(manager.getByRole('spinbutton', { name: 'Tamanho do tabuleiro (px)' })).toHaveValue('684');
  await manager.getByRole('button', { name: 'Exercícios', exact: true }).click();
  await expect(manager.getByRole('checkbox', { name: 'Dicas', exact: true })).toBeChecked();
  await manager.getByRole('searchbox', { name: 'Buscar ajustes' }).fill('dica');
  await expect(manager.getByRole('checkbox', { name: 'Dicas', exact: true })).toBeChecked();
  await manager.getByRole('searchbox', { name: 'Buscar ajustes' }).clear();
  await manager.getByRole('spinbutton', { name: 'Erros permitidos por cartão' }).fill('0');
  await expect(manager.getByRole('status')).toHaveText('Alterações por salvar');
  await manager.getByRole('button', { name: 'Salvar', exact: true }).click();
  await expect(manager.getByRole('status')).toHaveText('Alterações salvas');
  await templates.getByRole('button', { name: 'Fechar' }).click();
  await expect(page.getByTestId('review-errors')).toHaveText('0/0');

  await page.getByRole('button', { name: 'Tema do tabuleiro' }).click();
  await page.getByRole('button', { name: 'Criar tema' }).click();
  await page.getByLabel('Nome do tema').fill('Jade');
  await page.getByLabel('Casas claras').fill('#c7ddc9');
  await page.getByRole('button', { name: 'Salvar e aplicar' }).click();
  await expect(page.locator('cg-board')).toHaveCSS('--board-light', '#c7ddc9');
  await move(page, 'a5', 'a4');
  await expect(page.getByRole('status')).toContainText('Limite excedido');
  await page.reload();
  await expect(page.locator('cg-board')).toHaveCSS('--board-light', '#c7ddc9');
});

test('fits the real board and visible controls on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await loadPreview(page);
  for (const layout of ['Revisão direta', 'Tabuleiro em foco']) {
    await page.getByRole('button', { name: layout }).click();
    const board = (await page.locator('.board-wrapper').boundingBox())!;
    expect(board.x).toBeGreaterThanOrEqual(0);
    expect(board.x + board.width).toBeLessThanOrEqual(390);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  }
});

test('creates a board palette from the real template editor and applies it to review', async ({ page }) => {
  await loadPreview(page);
  await page.getByText('AnkiChess', { exact: true }).click();
  await page.getByRole('button', { name: 'Gerenciar modelos' }).click();
  const templates = page.getByRole('dialog', { name: 'Gerenciar modelos' });
  const manager = templates.frameLocator('iframe');
  await manager.getByRole('searchbox', { name: 'Buscar ajustes' }).fill('tema tabuleiro');
  await manager.getByRole('button', { name: 'Tema do tabuleiro', exact: true }).click();
  await expect(manager.getByRole('button', { name: 'Sépia', exact: true })).toBeVisible();
  await manager.getByRole('button', { name: 'Criar tema de tabuleiro…' }).click();
  const editor = manager.getByRole('dialog', { name: 'Novo tema de tabuleiro' });
  await expect(editor.locator('piece').first()).toBeVisible();
  await editor.getByLabel('Nome do tema').fill('Jade Desktop');
  await editor.getByLabel('Casas claras').fill('#c7ddc9');
  await editor.getByLabel('Casas escuras').fill('#234637');
  await expect(editor.locator('cg-board')).toHaveCSS('--board-dark', '#234637');
  await editor.getByRole('button', { name: 'Salvar e aplicar' }).click();
  await expect(editor).toBeHidden();
  await manager.getByRole('button', { name: 'Salvar', exact: true }).click();
  await expect(manager.getByRole('status')).toHaveText('Alterações salvas');
  await templates.getByRole('button', { name: 'Fechar' }).click();
  await expect(page.locator('#board cg-board')).toHaveCSS('--board-light', '#c7ddc9');
  await page.reload();
  await expect(page.locator('#board cg-board')).toHaveCSS('--board-dark', '#234637');
});

test('copies current settings to an existing template and persists them on Save', async ({ page }) => {
  await loadPreview(page);
  await page.getByText('AnkiChess', { exact: true }).click();
  await page.getByRole('button', { name: 'Gerenciar modelos' }).click();
  const templates = page.getByRole('dialog', { name: 'Gerenciar modelos' });
  const manager = templates.frameLocator('iframe');
  const copy = manager.getByRole('button', { name: 'Copiar ajustes…', exact: true });
  const limit = manager.getByRole('spinbutton', { name: 'Erros permitidos por cartão' });
  await limit.fill('3');
  await copy.click();
  const dialog = manager.getByRole('dialog', { name: 'Copiar ajustes', exact: true });
  await expect(dialog).toContainText('AnkiChess · Card 1');
  await dialog.getByLabel('Cartão de destino').selectOption({ label: 'Pretas' });
  await dialog.getByRole('button', { name: 'Copiar ajustes', exact: true }).click();
  await expect(manager.getByRole('button', { name: /AnkiChess — Repertório/ })).toBeVisible();
  await expect(limit).toHaveValue('3');
  await manager.getByRole('button', { name: 'Modelo de cartão', exact: true }).click();
  await expect(manager.getByRole('checkbox', { name: 'Adversário joga primeiro' })).toBeChecked();
  await manager.getByRole('button', { name: 'Salvar', exact: true }).click();
  await expect(manager.getByRole('status')).toHaveText('Alterações salvas');

  await templates.getByRole('button', { name: 'Fechar' }).click();
  await page.getByText('AnkiChess', { exact: true }).click();
  await page.getByRole('button', { name: 'Gerenciar modelos' }).click();
  await manager.getByRole('button', { name: 'AnkiChess', exact: false }).click();
  await manager.getByText('AnkiChess — Repertório', { exact: true }).click();
  await manager.getByRole('button', { name: /Brancas/ }).click();
  await manager.getByRole('button', { name: 'Pretas', exact: true }).click();
  await expect(limit).toHaveValue('3');
  await copy.click();
  await dialog.getByLabel('Cartão de destino').selectOption({ label: 'Brancas' });
  await dialog.getByLabel('Incluir lado a jogar e modo de estudo').check();
  await dialog.getByRole('button', { name: 'Copiar ajustes', exact: true }).click();
  await manager.getByRole('button', { name: 'Modelo de cartão', exact: true }).click();
  await expect(manager.getByRole('checkbox', { name: 'Adversário joga primeiro' })).toBeChecked();
});

for (const language of ['pt-BR', 'en'] as const) {
  test(`shows actual template controls and descriptions in ${language}`, async ({ page }) => {
    await page.addInitScript((locale) => { window.ANKI_CHESS_LANGUAGE = locale; }, language);
    await loadPreview(page);
    await page.getByText('AnkiChess', { exact: true }).click();
    await page.getByRole('button', { name: 'Gerenciar modelos' }).click();
    const manager = page.frameLocator('iframe[title="Ajustes dos modelos de cartão do AnkiChess"]');
    const sections = language === 'pt-BR'
      ? ['Stockfish', 'Tabuleiro', 'Exercícios', 'Configurações da IA', 'Modelo de cartão', 'Aparência']
      : ['Stockfish', 'Board', 'Puzzle', 'AI Settings', 'Template', 'Appearance'];
    const sidebar = manager.getByRole('navigation');
    await expect(sidebar.getByRole('button')).toHaveText(sections);
    await expect(manager.getByRole('heading', { name: sections[2], exact: true })).toBeVisible();
    await sidebar.getByRole('button', { name: 'Stockfish' }).click();
    await expect(manager.getByRole('spinbutton', {
      name: language === 'pt-BR' ? 'Tempo de análise (s)' : 'Thinking Time (s)',
    })).toBeVisible();
    await expect(manager.getByText(language === 'pt-BR'
      ? 'Tempo padrão que o Stockfish usa para analisar a posição.'
      : 'Default Thinking time for analysis')).toBeVisible();
    if (language === 'pt-BR') {
      await manager.getByRole('searchbox', { name: 'Buscar ajustes' }).fill('duracao animacao');
      await expect(manager.getByRole('spinbutton', { name: 'Duração da animação (ms)' })).toBeVisible();
      await expect(manager.getByTitle('Adicionar tipo de nota')).toBeVisible();
    }
  });
}
