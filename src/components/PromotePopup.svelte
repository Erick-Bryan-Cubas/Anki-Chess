<script lang="ts">
  import type { ChessJsPromotions } from '$Types/ChessStructs';
  import type { GameStore } from '$stores/gameStore.svelte';
  import { handleUserMove } from '$features/chessJs/puzzleLogic';
  import { pieceSprites } from '$utils/toolkit/pieceSprites';
  import { getContext } from 'svelte';
  import { moveAudio } from '$features/audio/audio';
  import { uiText } from '$utils/configs/language';

  // Retrieve the instance created by the parent
  const gameStore = getContext<GameStore>('GAME_STORE');

  const currentSprite = $derived(
    pieceSprites[gameStore.config.pieceTheme] || pieceSprites['cburnett'],
  );

  const turnColor = $derived(gameStore.turn[0]); // 'w' or 'b'
  const orientation = $derived(gameStore.orientation[0]);

  const bgY = $derived(turnColor === 'w' ? '0%' : '100%'); // Select top or bottom row

  const CHOICES: ReadonlyArray<{
    role: ChessJsPromotions;
    bgX: string;
    en: string;
    pt: string;
  }> = [
    { role: 'q', bgX: '20%', en: 'Promote to Queen', pt: 'Promover para Dama' },
    { role: 'r', bgX: '40%', en: 'Promote to Rook', pt: 'Promover para Torre' },
    { role: 'b', bgX: '60%', en: 'Promote to Bishop', pt: 'Promover para Bispo' },
    { role: 'n', bgX: '80%', en: 'Promote to Knight', pt: 'Promover para Cavalo' },
  ];

  function select(role: ChessJsPromotions) {
    if (!gameStore.pendingPromotion) return;

    const { from, to } = gameStore.pendingPromotion;

    handleUserMove(gameStore, from, to, undefined, role);
    gameStore.customAnimation({ preFen: gameStore.fen, animate: true });
    if (gameStore.currentMove?.from === from && gameStore.currentMove?.to === to)
      moveAudio(gameStore.currentMove);
    gameStore.pendingPromotion = null;
  }

  function cancelPopup() {
    gameStore.cancelPromotion();
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.preventDefault();
      cancelPopup();
    }
  }
</script>

<svelte:window onkeydown={gameStore.pendingPromotion ? handleWindowKeydown : null} />

{#if gameStore.pendingPromotion}
  <div
    id="promoteButtonsContainer"
    class:top={turnColor === orientation}
    class:bottom={turnColor !== orientation}
    role="dialog"
    aria-label={uiText('Choose promotion piece', 'Escolha a peça da promoção')}
  >
    {#each CHOICES as choice (choice.role)}
      <button
        class="promoteBtn"
        aria-label={uiText(choice.en, choice.pt)}
        title={uiText(choice.en, choice.pt)}
        onclick={() => select(choice.role)}
      >
        <div
          class="promotePiece"
          style="background-image: url('{currentSprite}'); background-position: {choice.bgX} {bgY};"
        ></div>
      </button>
    {/each}
  </div>
  <div
    id="overlay"
    role="button"
    tabindex="0"
    aria-label={uiText('Cancel promotion', 'Cancelar promoção')}
    onclick={() => cancelPopup()}
    onkeydown={(e) => {
      if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') cancelPopup();
    }}
  ></div>
{/if}

<style lang="scss">
  button {
    &.promoteBtn {
      all: unset;
      @include flex-center;
      @include board-square-size;
      margin: 6px;
      background-color: var(--surface-primary);
      border: 1px solid var(--line-strong);
      border-radius: var(--border-radius-global);
      box-shadow: var(--shadow-main);
      z-index: 100;
      cursor: pointer;
      transition: background-color 120ms #{$ease-fluent}, border-color 120ms #{$ease-fluent};

      @include can-hover {
        &:hover {
          background-color: var(--accent-soft);
          border-color: var(--accent-border);
        }
      }

      &:active {
        background-color: var(--surface-hover);
      }

      &:focus-visible {
        @include focus-ring;
      }

      .promotePiece {
        margin: 0;
        @include board-square-size;
        background-size: 600% 200%; /* Stretch the sprite across the container */
      }
    }
  }

  #promoteButtonsContainer {
    @include flex-center;
    margin: $board-border-width;
    position: absolute;
    left: 0;
    height: calc(var(--board-size) * 0.22);
    background: var(--surface-secondary);
    border: 1px solid var(--line-strong);
    width: calc(100% - $board-border-width * 2);
    box-sizing: border-box;
    box-shadow: var(--shadow-strong);
    z-index: 100;
    border-radius: var(--radius-container);
    &.top {
      top: $player-bar;
    }
    &.bottom {
      bottom: $player-bar;
    }
  }

  #overlay {
    height: 100dvh;
    width: 100dvw;
    position: fixed;
    top: 0;
    left: 0;
    z-index: 99;
    background: rgba(0, 0, 0, 0.42);
  }
</style>
