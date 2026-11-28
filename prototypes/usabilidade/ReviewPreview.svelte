<script lang="ts">
  import { tick } from 'svelte';
  import App from '../../src/App.svelte';
  import type { GameStore } from '$stores/gameStore.svelte';
  import { userConfig } from '$stores/userConfig.svelte';
  import { BOARD_THEMES } from '$utils/themeData';
  import { readTemplates, reviewerCard, writeTemplates } from './templateSession';
  import studyView from './desktop/estudos.png';
  import chapterView from './desktop/capitulos.png';
  import puzzleView from './desktop/puzzles.png';
  import gameView from './desktop/partidas.png';

  type Layout = 'current' | 'direct' | 'focus';

  // The position is transcribed from the supplied screenshot. Stockfish's line
  // is shortened to two black moves for exercising the review states.
  const pgn = `
[SetUp "1"]
[FEN "3r2k1/pp2ppbp/2n3p1/qr3b2/5B2/2N2N1P/PP2QPP1/2R2RK1 b - - 0 1"]

1... Bd3 (1... Qa4 {A dama fica pendurada.} 2. Nxa4) 2. Qe3 Bxf1
  (2... h6 3. Qxe7) *
`;
  const note = `<h3>Exercício - Jogam as pretas e ganham</h3>
    <p>#PL04 - Pensamento lógico<br>
    Autor: <a href="https://lichess.org/@/Bryan_Maroto" target="_blank" rel="noreferrer">Bryan_Maroto</a><br>
    <a href="https://lichess.org/" target="_blank" rel="noreferrer">Lichess</a></p>`;

  const layouts: { key: Layout; label: string }[] = [
    { key: 'current', label: 'Atual' },
    { key: 'direct', label: 'Revisão direta' },
    { key: 'focus', label: 'Tabuleiro em foco' },
  ];
  const themeLabels: Record<string, string> = { wood: 'Madeira', sepia: 'Sépia', green: 'Verde', blue: 'Azul' };
  const resultLabels = {
    pass: ['Resolvido', 'Dentro do limite e sem dica.'],
    assisted: ['Com ajuda', 'Repita para tentar sem dica.'],
    fail: ['Limite excedido', 'Repita o cartão.'],
  } as const;
  const importViews = [
    { label: 'Estudos', image: studyView, alt: 'Tela inicial de Estudos, com links do Lichess, opções de PGN e estudos já importados.' },
    { label: 'Capítulos carregados', image: chapterView, alt: 'Lista filtrável de capítulos com seleção, situação, lado, tipo de nota, baralho e prévia do tabuleiro.' },
    { label: 'Puzzles', image: puzzleView, alt: 'Puzzles do Lichess, com links, histórico, sincronização, filtros e destino.' },
    { label: 'Partidas', image: gameView, alt: 'Importação de partidas do Chess.com e do Lichess, com lado, tipos de cartão e opções de análise.' },
  ];
  const themeStorageKey = 'ankichess:review-preview-themes';
  const customThemes: Record<string, { light: string; dark: string }> = Object.create(null);
  const hexColor = /^#[0-9a-f]{6}$/i;

  try {
    for (const [name, palette] of Object.entries(JSON.parse(sessionStorage.getItem(themeStorageKey) ?? '{}'))) {
      if (Object.hasOwn(BOARD_THEMES, name) || Object.hasOwn(Object.prototype, name)) continue;
      if (palette && typeof palette === 'object' && 'light' in palette && 'dark' in palette &&
        typeof palette.light === 'string' && typeof palette.dark === 'string' &&
        hexColor.test(palette.light) && hexColor.test(palette.dark)) {
        customThemes[name] = { light: palette.light, dark: palette.dark };
        BOARD_THEMES[name] = customThemes[name];
      }
    }
  } catch {
    // The preview still works when session storage is unavailable.
  }

  let layout = $state<Layout>('direct');
  let attempt = $state(0);
  let showingAnswer = $state(false);
  let allowedMistakes = $derived(userConfig.opts.limitErrorsPerCard ? userConfig.opts.errorsPerCard : undefined);
  let themes = $state(Object.keys(BOARD_THEMES));

  let createTheme = $state(false);
  let newName = $state('');
  let light = $state('#b2dbc0');
  let dark = $state('#426f59');
  let themeError = $state('');
  let commandMenu: HTMLDetailsElement;
  let templateDialog: HTMLDialogElement;
  let templateFrame = $state<HTMLIFrameElement>();
  let templatesOpen = $state(false);
  let themeDialog: HTMLDialogElement;
  let importDialog: HTMLDialogElement;
  let importView = $state(importViews[0]);

  function restart() {
    showingAnswer = false;
    attempt++;
  }

  function changeLayout(next: Layout) {
    if (layout === next) return;
    const changesRules = layout === 'current' || next === 'current';
    layout = next;
    if (changesRules) restart();
  }

  function showAnswer() {
    if (!window.updateChessMode) return;
    window.updateChessMode('Viewer');
    showingAnswer = true;
  }

  function openTemplates() {
    const models = readTemplates();
    const card = reviewerCard(models);
    if (card) {
      card.config = $state.snapshot(userConfig.opts);
      writeTemplates(models);
    }
    commandMenu.open = false;
    templateDialog.showModal();
    templatesOpen = true;
  }

  async function updateReviewTemplate(event: MessageEvent) {
    if (!templatesOpen || event.origin !== window.location.origin ||
        event.source !== templateFrame?.contentWindow || event.data !== 'ankichess:preview-templates-saved') return;
    const card = reviewerCard(readTemplates());
    if (!card) return;
    const { config } = card;
    if (JSON.stringify(config) === JSON.stringify($state.snapshot(userConfig.opts))) return;
    window.USER_CONFIG = config;
    userConfig.opts = config;
    await tick();
    restart();
  }

  function saveTheme(event: SubmitEvent) {
    event.preventDefault();
    const name = newName.trim();
    if (!name || Object.hasOwn(Object.prototype, name)) {
      themeError = 'Escolha um nome para o tema.';
      return;
    }
    if (themes.some((key) => [key, themeLabels[key]].some((value) => value?.toLowerCase() === name.toLowerCase()))) {
      themeError = 'Já existe um tema com esse nome.';
      return;
    }
    if (light === dark) {
      themeError = 'Escolha cores diferentes para as casas.';
      return;
    }
    customThemes[name] = { light, dark };
    BOARD_THEMES[name] = customThemes[name];
    themes = [...themes, name];
    userConfig.opts.boardTheme = name;
    try {
      sessionStorage.setItem(themeStorageKey, JSON.stringify(customThemes));
    } catch {
      // Keep the theme available until the preview closes.
    }
    newName = '';
    createTheme = false;
    themeError = '';
    themeDialog.close();
  }
</script>

<svelte:window onmessage={updateReviewTemplate} />

{#snippet feedback(game: GameStore)}
  {#if layout !== 'current'}
    {@const score = game.puzzleScore}
    {@const result = score === 'pass' || score === 'assisted' || score === 'fail' ? resultLabels[score] : null}
    <section class="review-attempt" aria-label="Tentativa" data-result={score ?? ''}>
      <div class="review-metrics">
        <span>Erros <strong data-testid="review-errors">{game.mistakesThisCard}{allowedMistakes === undefined ? '' : `/${allowedMistakes}`}</strong></span>
        <span>{game.usedHint ? 'Dica usada' : 'Sem dica'}</span>
      </div>
      <div class="review-outcome" role="status">
        {#if result}
          <strong>{result[0]}</strong>
          <span>{result[1]}</span>
        {:else if showingAnswer}
          <strong>Resposta</strong>
          <span>Explore os lances da solução.</span>
        {:else if game.isRefuting || game.wrongMove}
          <strong>Lance incorreto</strong>
          <span>Você ainda pode corrigir.</span>
        {:else}
          <span>Encontre a melhor continuação.</span>
        {/if}
      </div>
    </section>
  {/if}
{/snippet}

<div class="review-preview" data-layout={layout}>
  <div class="preview-controls" aria-label="Controles da prévia">
    <div class="preview-layouts" role="group" aria-label="Comparar layouts">
      {#each layouts as option}
        <button type="button" aria-pressed={layout === option.key} onclick={() => changeLayout(option.key)}>
          {option.label}
        </button>
      {/each}
    </div>
    <div class="preview-actions">
      <button type="button" onclick={() => themeDialog.showModal()}>Tema do tabuleiro</button>
      <button type="button" onclick={restart}>Reiniciar</button>
    </div>
  </div>
  <header class="preview-anki-bar">
    <span class="preview-anki-logo">Anki</span>
    <div class="preview-nav" aria-hidden="true"><span>Baralhos</span><span>Adicionar</span><span>Navegar</span><span>Estatísticas</span><span>Sincronizar</span></div>
    <details bind:this={commandMenu} class="preview-menu">
      <summary>AnkiChess</summary>
      <div>
        <button type="button" onclick={() => { commandMenu.open = false; importDialog.showModal(); }}>Abrir importador</button>
        <button type="button" onclick={openTemplates}>Gerenciar modelos</button>
      </div>
    </details>
  </header>

  <main id="chessRs-root">
    {#key attempt}
      <App
        rawPgn={pgn}
        boardMode="Puzzle"
        userText={note}
        reviewPreview={{ feedback, mistakeLimit: layout === 'current' ? null : allowedMistakes }}
      />
    {/key}
  </main>
  <footer class="preview-review-bar">
    {#if showingAnswer}
      <button type="button" onclick={restart}>Refazer cartão</button>
    {:else}
      <button type="button" class="preview-primary" onclick={showAnswer}>Mostrar resposta</button>
    {/if}
  </footer>

  <dialog bind:this={templateDialog} class="preview-template-dialog" aria-labelledby="preview-template-title" onclose={() => (templatesOpen = false)}>
    <header>
      <div>
        <h2 id="preview-template-title">Gerenciar modelos</h2>
        <p>Tipos de nota de exemplo. Salvar aplica os ajustes do Card 1 de AnkiChess à revisão.</p>
      </div>
      <button onclick={() => templateDialog.close()}>Fechar</button>
    </header>
    {#if templatesOpen}
      <iframe bind:this={templateFrame} title="Ajustes dos modelos de cartão do AnkiChess" src="./templates.html"></iframe>
    {/if}
  </dialog>
  <dialog bind:this={themeDialog} aria-labelledby="preview-theme-title">
    <header><h2 id="preview-theme-title">Tema do tabuleiro</h2><button onclick={() => themeDialog.close()}>Fechar</button></header>
    <div class="preview-dialog-body">
      <label>Tema ativo
        <select value={userConfig.opts.boardTheme} onchange={(event) => (userConfig.opts.boardTheme = event.currentTarget.value)}>
          {#each themes as key}<option value={key}>{themeLabels[key] ?? key}</option>{/each}
        </select>
      </label>
      <button type="button" aria-expanded={createTheme} onclick={() => (createTheme = !createTheme)}>Criar tema</button>
      {#if createTheme}
        <form class="preview-theme-form" onsubmit={saveTheme}>
          <label>Nome do tema<input bind:value={newName} maxlength="32" required></label>
          <div class="preview-color-row">
            <label>Casas claras<input type="color" bind:value={light}></label>
            <label>Casas escuras<input type="color" bind:value={dark}></label>
            <div class="preview-palette" style:--swatch-light={light} style:--swatch-dark={dark} role="img" aria-label="Amostra do tema"></div>
          </div>
          {#if themeError}<p role="alert" class="preview-error">{themeError}</p>{/if}
          <button class="preview-primary" type="submit">Salvar e aplicar</button>
        </form>
      {/if}
    </div>
  </dialog>
  <dialog bind:this={importDialog} class="preview-import-dialog" aria-labelledby="preview-import-title">
    <header>
      <div>
        <h2 id="preview-import-title">Importador AnkiChess</h2>
        <p>Capturas do Anki Desktop. As opções abaixo alternam as telas.</p>
      </div>
      <button onclick={() => importDialog.close()}>Fechar</button>
    </header>
    <div class="preview-layouts preview-import-views" role="group" aria-label="Telas do importador">
      {#each importViews as view}
        <button type="button" aria-pressed={importView === view} onclick={() => (importView = view)}>{view.label}</button>
      {/each}
    </div>
    <div class="preview-import-capture">
      <img src={importView.image} alt={importView.alt} width="1250" height="760">
    </div>
  </dialog>
</div>
