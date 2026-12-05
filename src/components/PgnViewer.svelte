<script lang="ts">
  import type { GameStore } from '$stores/gameStore.svelte';
  import type { PgnPath, CustomPgnMove } from '$Types/ChessStructs';
  import { getContext } from 'svelte';
  import PgnViewer from './PgnViewer.svelte';
  import { nags, isNagKey } from '$features/pgn/nags';
  import { blunderNags } from '$features/board/arrows';

  // Retrieve the instance created by the parent
  const gameStore = getContext<GameStore>('GAME_STORE');

  let {
    moves: passedMoves = undefined,
    isVariation = false,
    withBrackets = false,
  } = $props();

  let moves = $derived(passedMoves ?? gameStore.rootMoves);
  let gameComment = $derived(gameStore.rootGame?.gameComment?.comment);

  const currentPgnPathKey = $derived(gameStore.currentPathKey);

  function parsePathKey(key: string): PgnPath {
    return key.split(',').map((step) => (step === 'v' ? 'v' : Number(step))) as PgnPath;
  }

  function selectPathKey(key: string) {
    if (!key || key === currentPgnPathKey) return;
    gameStore.pgnPath = parsePathKey(key);
  }

  // Auto-scroll runs ONLY on the root PgnViewer (never in recursive variations — avoids 53x queries/frame)
  let lastScrollTime = 0;
  $effect(() => {
    if (isVariation) return;
    const activeKey = currentPgnPathKey;
    const now = performance.now();
    const rapid = now - lastScrollTime < 220;
    lastScrollTime = now;
    const frameId = requestAnimationFrame(() => {
      const container = document.getElementById('pgnViewer');
      const activeEl = container?.querySelector(`[data-path-key="${activeKey}"]`);
      if (activeEl) {
        activeEl.scrollIntoView({
          behavior: rapid ? 'auto' : 'smooth',
          block: 'nearest',
          inline: 'start',
        });
      }
    });
    return () => cancelAnimationFrame(frameId);
  });

  // Delegated click, keyboard, and NAG tooltip handlers attached once to #pgnViewer
  $effect(() => {
    if (isVariation) return;
    const container = document.getElementById('pgnViewer');
    if (!container) return;

    let tooltip: HTMLDivElement | null = null;
    let hoveredTarget: HTMLElement | null = null;

    function removeTooltip() {
      if (tooltip) {
        tooltip.remove();
        tooltip = null;
      }
      hoveredTarget = null;
    }

    function showTooltip(node: HTMLElement, text: string) {
      removeTooltip();
      hoveredTarget = node;
      tooltip = document.createElement('div');
      tooltip.className = 'nagTooltip global';
      tooltip.textContent = text;
      document.body.appendChild(tooltip);

      const nodeRect = node.getBoundingClientRect();
      const tooltipRect = tooltip.getBoundingClientRect();
      let top = nodeRect.top - tooltipRect.height - 8;
      let left = nodeRect.left + nodeRect.width / 2 - tooltipRect.width / 2;
      if (top < 0) top = nodeRect.bottom + 8;
      if (left < 8) left = 8;
      if (left + tooltipRect.width > window.innerWidth - 8) {
        left = window.innerWidth - tooltipRect.width - 8;
      }
      tooltip.style.top = `${top}px`;
      tooltip.style.left = `${left}px`;
      requestAnimationFrame(() => tooltip?.classList.add('visible'));
    }

    const onClick = (event: MouseEvent) => {
      const moveEl = (event.target as Element | null)?.closest<HTMLElement>('.move[data-path-key]');
      if (!moveEl || !container.contains(moveEl)) return;
      selectPathKey(moveEl.dataset.pathKey ?? '');
    };

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      const moveEl = (event.target as Element | null)?.closest<HTMLElement>('.move[data-path-key]');
      if (!moveEl || !container.contains(moveEl)) return;
      event.preventDefault();
      selectPathKey(moveEl.dataset.pathKey ?? '');
    };

    const onMouseOver = (event: MouseEvent) => {
      const moveEl = (event.target as Element | null)?.closest<HTMLElement>('.move[data-nag-title]');
      if (!moveEl || !container.contains(moveEl)) {
        if (hoveredTarget) removeTooltip();
        return;
      }
      if (moveEl === hoveredTarget) return;
      const title = moveEl.dataset.nagTitle;
      if (title) showTooltip(moveEl, title);
    };

    const onMouseOut = (event: MouseEvent) => {
      if (!hoveredTarget) return;
      const next = event.relatedTarget as Node | null;
      if (next && hoveredTarget.contains(next)) return;
      removeTooltip();
    };

    container.addEventListener('click', onClick);
    container.addEventListener('keydown', onKeyDown);
    container.addEventListener('mouseover', onMouseOver);
    container.addEventListener('mouseout', onMouseOut);

    return () => {
      container.removeEventListener('click', onClick);
      container.removeEventListener('keydown', onKeyDown);
      container.removeEventListener('mouseover', onMouseOver);
      container.removeEventListener('mouseout', onMouseOut);
      removeTooltip();
    };
  });

  function getNagDetails(move: CustomPgnMove) {
    const key = move.nag?.find(isNagKey);
    if (!key) return null;

    let nagClass = '';
    if (blunderNags.includes(key)) nagClass = 'nag-fail';
    else if (key === '$1') nagClass = 'nag-pass';
    else if (key === '$3') nagClass = 'nag-perfect';

    return {
      title: nags[key]?.[0],
      symbol: nags[key]?.[1],
      nagClass,
    };
  }
</script>

{#snippet nullItem()}
  <span class="nullMove">…</span>
{/snippet}

{#snippet moveNum(move: CustomPgnMove)}
  <span class="move-number">
    {move.moveNumber}{move.turn === 'b' && isVariation ? '...' : '.'}
  </span>
{/snippet}

{#if gameComment && !isVariation}
  <span class="comment">{gameComment}</span>
{/if}

{#if withBrackets}<span class="altLineBracket">(</span>{/if}
{#if moves}
  {#each moves as move, i (move.pgnPath.join(','))}
    {#if i === 0 && move.turn === 'b'}
      {#if isVariation}
        {@render moveNum(move)}
      {:else}
        {@render moveNum(move)}
        {@render nullItem()}
      {/if}
    {/if}

    {#if move.turn === 'w'}
      {@render moveNum(move)}
    {/if}

    {@const pathKey = move.pgnPath.join(',')}
    {@const nag = getNagDetails(move)}

    <span
      class="move tappable"
      class:current={pathKey === currentPgnPathKey}
      data-path-key={pathKey}
      data-nag-title={nag?.title}
      role="button"
      tabindex="0"
    >
      {move.notation.notation}
      {#if nag?.symbol}
        <span class="moveNag {nag.nagClass ?? ''}">
          {nag.symbol}
        </span>
      {/if}
    </span>

    {#if move.commentAfter}
      {#if move.turn === 'w' && !isVariation}
        {@render nullItem()}
      {/if}
      <span
        class="comment"
        class:has-variation={!isVariation && move.variations?.length > 0}
        class:lastContainer={i === moves.length - 1}
      >
        {move.commentAfter}
      </span>

      {#if move.turn === 'w' && i < moves.length - 1 && !isVariation && !move.variations?.length}
        {@render moveNum(move)}
        {@render nullItem()}
      {/if}
    {/if}

    {#if move.variations && move.variations.length > 0}
      {#if move.turn === 'w' && !move.commentAfter && !isVariation}
        {@render nullItem()}
      {/if}

      {#snippet variationLoop()}
        {#each move.variations as variationLine, v_idx (v_idx)}
          {#if !isVariation}
            <div class:variation-row={!isVariation} class:separator={!isVariation && v_idx > 0}>
              <PgnViewer moves={variationLine} isVariation={true} withBrackets={isVariation} />
              {#if isVariation && v_idx < move.variations.length - 1}
                <span class="sub-var-spacing"> </span>
              {/if}
            </div>
          {:else}
            <PgnViewer moves={variationLine} isVariation={true} withBrackets={isVariation} />
          {/if}
        {/each}
      {/snippet}

      {#if !isVariation}
        <div class="altLine top-level-container" class:lastContainer={i === moves.length - 1}>
          {@render variationLoop()}
        </div>
      {:else}
        {@render variationLoop()}

        {#if i < moves.length - 1}
          {#if move.turn === 'w'}
            {@render moveNum(move)}
          {/if}
        {/if}
      {/if}

      {#if move.turn === 'w' && i < moves.length - 1 && !isVariation}
        {@render moveNum(move)}
        {@render nullItem()}
      {/if}
    {/if}

    {#if i === moves.length - 1 && move.turn === 'w' && !isVariation && !move.commentAfter && (!move.variations || move.variations.length === 0)}
      {@render nullItem()}
    {/if}
  {/each}
{/if}
{#if withBrackets}<span class="altLineBracket">)</span>{/if}

<style lang="scss">
  .move-number {
    font-variant-numeric: tabular-nums;
    font-size: 0.85em;
    color: var(--text-muted);
    padding: 0.35em 0.55em;
    min-width: 2.1em;
    background-color: var(--surface-secondary);
    border-right: 1px solid var(--line-soft);
    border-bottom: 1px solid var(--line-soft);
    justify-content: flex-end;
    display: flex;
    align-items: center;
  }

  .move,
  .nullMove {
    padding: 0.35em 0.55em;
    background-color: var(--surface-primary);
    border-bottom: 1px solid var(--line-soft);
    display: flex;
    align-items: center;
    justify-content: flex-start;
  }

  .move {
    @include unselectable;
    scroll-margin-top: calc($button-size-calc + 16px);
    cursor: pointer;
    position: relative;
    box-sizing: border-box;
    font-weight: 500;
    transition: background-color 110ms #{$ease-fluent}, color 110ms #{$ease-fluent};

    &:focus-visible {
      @include focus-ring;
      outline-offset: -2px;
      z-index: 2;
    }

    @include can-hover {
      &:hover:not(.current) {
        background: var(--chip-bg);
      }
    }

    &.current {
      background: var(--accent-soft);
      color: var(--text-primary);
      font-weight: 700;
      box-shadow: inset 2px 0 0 var(--accent);
      cursor: default;
    }

    .moveNag {
      padding-left: 0.28em;
      font-weight: 700;
      color: var(--text-soft);
      &.nag-fail {
        color: var(--fail-text);
      }
      &.nag-pass {
        color: var(--pass-text);
      }
      &.nag-perfect {
        color: var(--status-perfect);
      }
    }
  }

  .nullMove {
    color: var(--text-muted);
    cursor: default;
  }

  .comment {
    grid-column: 1 / -1;
    font-style: normal;
    font-size: 0.88em;
    line-height: 1.48;
    color: var(--text-primary);
    padding: 0.55em 0.8em;
    background: var(--surface-secondary);
    border-left: 3px solid var(--line-strong);
    border-bottom: 1px solid var(--line-soft);
    text-align: start;
    white-space: pre-line;
    position: relative;

    &.has-variation:not(.altLine) {
      border-bottom: 1px solid var(--line-soft);
    }
  }

  .altLine {
    grid-column: 1 / -1;
    background: color-mix(in srgb, var(--surface-secondary) 70%, var(--surface-primary));
    color: var(--text-soft);
    font-size: 0.84em;
    font-style: normal;
    padding: 0.35em 0.55em;
    border-left: 2px solid var(--line-soft);
    border-bottom: 1px solid var(--line-soft);

    :global(span) {
      background-color: transparent;
      border-bottom: none;
      margin: 0;
      padding: 0.16em 0.28em;
    }
    :global(.altLineBracket) {
      color: var(--text-muted);
      font-weight: 600;
    }
    :global(.move) {
      border-radius: 4px;
      font-weight: 500;
      color: var(--text-primary);
    }
    :global(.move.current) {
      background: var(--accent-soft);
      box-shadow: none;
      font-weight: 700;
    }
    @include can-hover {
      :global(.move:hover:not(.current)) {
        background: var(--chip-bg);
      }
    }

    :global(.move-number) {
      font-weight: 600;
      min-width: auto;
      background-color: transparent;
      border-right: 0;
      color: var(--text-muted);
      padding-right: 0.15em;
    }

    :global(.comment) {
      margin: 0.15em 0;
      padding: 0.15em 0.35em;
      border: 0;
      background: transparent;
      color: var(--text-soft);
      font-size: 0.94em;
      display: inline;
    }
  }

  .top-level-container {
    display: flex;
    flex-direction: column;
    gap: 0.3em;
    padding-left: 0.7em;
  }

  .lastContainer {
    border-bottom: 0;
  }

  .variation-row {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    row-gap: 2px;

    &.separator {
      border-top: 1px solid var(--line-soft);
      padding-top: 0.3em;
      margin-top: 0.15em;
    }
  }

  :global(.nagTooltip.global) {
    text-align: center;
    position: fixed;
    z-index: 9999;
    background: var(--surface-secondary);
    color: var(--text-primary);
    box-shadow: var(--shadow-strong);
    padding: 4px 8px;
    border-radius: var(--border-radius-global);
    border: 1px solid var(--line-strong);
    font-size: 0.78rem;
    font-style: normal;
    max-width: 220px;
    pointer-events: none;
    opacity: 0;
    transition: opacity 120ms #{$ease-fluent};
  }

  :global(.nagTooltip.global.visible) {
    opacity: 1 !important;
  }
</style>
