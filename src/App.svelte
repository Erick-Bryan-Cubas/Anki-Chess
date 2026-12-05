<script lang="ts">
  import ChessgroundBoard from '$components/ChessgroundBoard.svelte';
  import ButtonsContainer from '$components/ButtonsContainer.svelte';
  import PromotePopup from '$components/PromotePopup.svelte';
  import PgnViewer from '$components/PgnViewer.svelte';
  import PlayerBar from '$components/PlayerBar.svelte';
  import PuzzleComments from '$components/PuzzleComments.svelte';
  import GameProvider from '$components/Providers/GameProvider.svelte';
  import EngineAnalysis from '$components/EngineAnalysis.svelte';
  import HelpWrapper from '$components/HelpWrapper.svelte';
  import ErrorPopup from '$components/ErrorPopup.svelte';
  import SettingsMenu from '$components/SettingsMenu.svelte';
  import HintButton from '$components/HintButton.svelte';
  import EvalButton from '$components/EvalButton.svelte';
  import PuzzleClock from '$components/PuzzleClock.svelte';
  import TemplateConfig from '$components/TemplateConfig.svelte';
  import BoardLayout from '$components/BoardLayout.svelte';
  import NoteText from '$components/NoteText.svelte';
  import BoardThemeEditor from '$components/BoardThemeEditor.svelte';
  import ReviewStatus from '$components/ReviewStatus.svelte';
  import { boardPalette } from '$stores/boardThemes.svelte';
  import { hasPgnComments } from '$features/pgn/pgnParsing';

  import { RenderScan } from 'svelte-render-scan';
  import type { Snippet } from 'svelte';
  import { userConfig } from '$stores/userConfig.svelte';
  import type { GameStore } from '$stores/gameStore.svelte';
  import type { BoardModes } from '$Types/ChessStructs';

  let { rawPgn: initialRawPgn, boardMode: initialBoardMode, userText, reviewPreview }: {
    rawPgn: string;
    boardMode: BoardModes;
    userText: string;
    reviewPreview?: {
      mistakeLimit?: number | null;
      feedback: Snippet<[GameStore]>;
    };
  } = $props();

  const preview = $derived(import.meta.env.DEV ? reviewPreview : undefined);

  // svelte-ignore state_referenced_locally
  let rawPgn = $state(initialRawPgn);
  // svelte-ignore state_referenced_locally
  let boardMode = $state(initialBoardMode);

  let isHelpOpen = $state(false);

  let themeColors = $derived(boardPalette(userConfig.opts));
  let showDevConfig = $state(false);
  let showFrontComments = $derived(
    boardMode !== 'Viewer' && userConfig.opts.frontComments && hasPgnComments(rawPgn),
  );
  let showComments = $derived(
    boardMode === 'Viewer' || (userConfig.opts.frontText && !!userText) || showFrontComments,
  );

  if (import.meta.env.DEV) {
    window.addEventListener('dev:toggleTemplateConfig', () => {
      showDevConfig = true;
    });
  }

  // Watch the root DOM element for attribute changes (Handles Anki Card Flips)
  $effect(() => {
    // Expose a direct reactive setter to the global window
    (window as any).updateChessMode = (newMode: string) => {
      if (boardMode !== newMode) {
        boardMode = newMode as typeof boardMode;
      }
    };

    (window as any).updateRawPgn = (newPgn: string) => {
      if (rawPgn !== newPgn) rawPgn = newPgn;
    };

    // Cleanup if the component unmounts
    return () => {
      delete (window as any).updateChessMode;
      delete (window as any).updateRawPgn;
    };
  });

  $effect(() => {
    // Apply on <html> (survives Anki overwriting body.className) and <body> (back-compat)
    const light = userConfig.opts.lightMode;
    document.documentElement.classList.toggle('light-theme', light);
    document.body.classList.toggle('light-theme', light);
  });

  $effect(() => {
    // Maximum board size; the viewport still limits it on small screens
    document.documentElement.style.setProperty('--board-max', `${userConfig.opts.boardSize}px`);
  });

  $effect(() => {
    // Room above and below the board for the player bars
    document.documentElement.classList.toggle('player-bars', userConfig.opts.playerBars);
  });
</script>

{#if import.meta.env.DEV && !preview}
  <RenderScan />
{/if}

{#if showDevConfig}
  <!-- Dark backdrop to dim the rest of the app -->
  <div style="position: fixed; inset: 0; background: rgba(0, 0, 0, 0.6); display: flex; align-items: center; justify-content: center; z-index: 999999;">

    <!-- 800x600 Modal Container (Matches Python QDialog) -->
    <div style="width: 800px; height: 600px; max-width: 95vw; max-height: 95vh; background: var(--surface-primary); border-radius: 8px; overflow: hidden; box-shadow: 0 10px 30px rgba(0,0,0,0.5);">
      <TemplateConfig onClose={() => (showDevConfig = false)} />
    </div>

  </div>
{/if}

{#if !showDevConfig}<BoardThemeEditor />{/if}
<HelpWrapper bind:isHelpOpen />
<GameProvider {rawPgn} {boardMode} persist={!preview} reviewMistakeLimit={preview?.mistakeLimit}>
  {#snippet children(game)}
  <ErrorPopup bind:isHelpOpen />
  <BoardLayout
    {themeColors}
    playerBars={userConfig.opts.playerBars}
    {showComments}
  >
    {#snippet comments()}
      {#if userText}
        <NoteText text={userText} joined={boardMode !== 'Viewer'} />
      {/if}
      {#if boardMode !== 'Viewer'}
        <!-- The front has no move buttons (they'd give the solution away): the hint and the menu -->
        <div id="sticky-container">
          <div id="buttons-container" class="menu-only">
            {#if !userConfig.opts.playerBars}
              <PuzzleClock standalone />
            {/if}
            <EvalButton labelled />
            <HintButton labelled />
            <SettingsMenu bind:isHelpOpen inToolbar labelled />
          </div>
          <!-- The attempt's status stays on top, above the comments, while they scroll -->
          <div id="status-container">
            {@render preview?.feedback(game)}
            {#if !preview}<ReviewStatus {game} />{/if}
          </div>
        </div>
      {/if}
      {#if showFrontComments}
        <PuzzleComments />
      {/if}
      {#if boardMode === 'Viewer'}
        {@render preview?.feedback(game)}
        {#if !preview}<ReviewStatus {game} />{/if}
        <div id="sticky-container">
          <div id="buttons-container">
            <ButtonsContainer />
            <SettingsMenu bind:isHelpOpen inToolbar />
          </div>
          <div id="analysis-container">
            <EngineAnalysis />
          </div>
        </div>
        <div id="pgnViewer">
          <PgnViewer />
        </div>
      {/if}
    {/snippet}
    {#snippet board()}
      {#if userConfig.opts.playerBars}
        <PlayerBar position="top" />
      {/if}
      <ChessgroundBoard />
      {#if userConfig.opts.playerBars}
        <PlayerBar position="bottom" />
      {/if}
      <PromotePopup />
    {/snippet}
    {#snippet outside()}
      {#if !showComments}
        <!-- No comment box for the hint and the menu: they float beside the board, never over a square -->
        <div id="floating-tools">
          {#if !preview}<ReviewStatus {game} compact />{/if}
          {#if !userConfig.opts.playerBars}
            <PuzzleClock standalone />
          {/if}
          <EvalButton />
          <HintButton />
          <SettingsMenu bind:isHelpOpen />
        </div>
      {/if}
    {/snippet}
  </BoardLayout>
  {/snippet}
</GameProvider>

<style lang="scss">
  #sticky-container {
    position: sticky;
    top: 0; /* Sticks to the top of the container when you scroll */
    z-index: 25;
    #buttons-container {
      @include flex-center;
      gap: 2px;
      border-bottom: var(--border-thin);
      background: var(--surface-secondary);
      padding: 4px 6px;

      // The front's few tools go to the end, as menus do in toolbars, under the note's text
      &.menu-only {
        justify-content: flex-end;
        gap: 6px;
        padding: 4px 12px 10px;
      }
    }
    #status-container {
      display: flow-root; // Keeps the status card's margins inside, so no comment shows through them
      background: var(--surface-primary); // The comment box's, so the card reads as the list's first item
      &:empty { display: none; }
    }
  }

  /*
   * Without the comment box, outside the board in a bottom corner. Landscape: in the comment
   * box's grid area (#container in BoardLayout), just left of the board. Portrait: the screen's
   * corner, under the board, within thumb reach.
   */
  #floating-tools {
    display: flex;
    align-items: center;
    gap: 4px;
    position: absolute;
    grid-area: one;
    right: 0;
    bottom: 0;
    margin: 8px;
    padding: 3px;
    border-radius: var(--radius-container);
    background: var(--surface-secondary);
    border: var(--border-thin);
    box-shadow: var(--shadow-main);
    max-width: calc(100% - 16px);
    z-index: 50; /* Under the popups */

    @media (orientation: portrait) {
      position: fixed;
      bottom: env(safe-area-inset-bottom, 0px);
    }
  }

  #pgnViewer {
    font-size: 0.94rem;
    background: var(--surface-primary);
    display: grid;
    grid-template-columns: auto 1fr 1fr; /* 3-column layout */
    border-bottom: var(--border-thin);
  }
</style>

