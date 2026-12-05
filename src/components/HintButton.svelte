<script lang="ts">
  import IconHint from '~icons/material-symbols/lightbulb-outline';
  import { getContext } from 'svelte';
  import type { GameStore } from '$stores/gameStore.svelte';
  import { showHint } from '$features/chessJs/puzzleLogic';
  import { uiText } from '$utils/configs/language';

  // labelled: a rounded button with the word, in the row under the note's text
  let { labelled = false }: { labelled?: boolean } = $props();

  const gameStore = getContext<GameStore>('GAME_STORE');

  // On the front while the puzzle is being solved
  const visible = $derived(
    gameStore.config.hints &&
      /^(Puzzle|Study)$/.test(gameStore.boardMode) &&
      !gameStore.isPuzzleComplete,
  );
  const disabled = $derived(!gameStore.hintMove || gameStore.hintLevel > 2 || gameStore.isRefuting);

  function handleKeydown(e: KeyboardEvent) {
    const typing = e.target instanceof Element && e.target.closest('input, textarea, [contenteditable], dialog');
    if (e.key.toLowerCase() !== 'h' || e.ctrlKey || e.metaKey || e.altKey || typing) return;
    showHint(gameStore);
  }
</script>

<svelte:window onkeydown={visible ? handleKeydown : null} />

{#if visible}
  <button
    id="hint-button"
    class="tappable"
    class:pill={labelled}
    title={uiText('Hint (H)', 'Dica (H)')}
    aria-label={uiText('Hint', 'Dica')}
    {disabled}
    onclick={() => showHint(gameStore)}
  >
    <IconHint />
    {#if labelled}<span class="label">{uiText('Hint', 'Dica')}</span>{/if}
    {#if gameStore.hintLevel}
      <span class="level">{labelled ? `${gameStore.hintLevel}/3` : gameStore.hintLevel}</span>
    {/if}
  </button>
{/if}

<style lang="scss">
  /* Placed by App, next to the settings menu: in the comment box's top row or floating with it */
  #hint-button {
    @include icon-btn;
    position: relative; /* For the level */

    .level {
      position: absolute;
      top: 2px;
      right: 3px;
      font-size: 0.62rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      line-height: 1;
      color: var(--status-assisted);
    }

    &.pill {
      @include pill-btn;

      .level {
        position: static;
        margin-left: 0;
        padding: 1px 5px;
        border-radius: 4px;
        background: color-mix(in srgb, var(--status-assisted) 18%, transparent);
        font-size: 0.7rem;
        color: var(--status-assisted);
      }
    }
  }
</style>
