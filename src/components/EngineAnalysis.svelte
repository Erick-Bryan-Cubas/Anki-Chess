<script lang="ts">
  import type { GameStore } from '$stores/gameStore.svelte';
  import type { AnalysisLine, EngineStore } from '$stores/engineStore.svelte';
  import { slide } from 'svelte/transition';
  import CustomInputs from './uiUtility/CustomInputs.svelte';
  import { getContext } from 'svelte';
  import IconArrowSplit from '~icons/material-symbols/arrow-split';
  import IconSearchGear from '~icons/material-symbols/search-gear';
  import { handleUserMove } from '$features/chessJs/puzzleLogic';
  import { moveAudio } from '$features/audio/audio';
  import { uiText } from '$utils/configs/language';

  const gameStore = getContext<GameStore>('GAME_STORE');
  const engineStore = getContext<EngineStore>('ENGINE_STORE');

  const config = $derived(gameStore.config);

  const checkmateWhiteWins = $derived(gameStore.isCheckmate && gameStore.turn === 'b');
  const topDepth = $derived(engineStore.analysisLines[0]?.depth ?? 0);

  function lineTone(line: AnalysisLine): 'white' | 'black' | 'equal' {
    if (line.isMate) return line.winChance >= 50 ? 'white' : 'black';
    if (Math.abs(line.scoreNormalized) < 35) return 'equal';
    return line.scoreNormalized > 0 ? 'white' : 'black';
  }

  // Helper to format score (+0.50, -1.20, M3)
  function formatScore(line: AnalysisLine) {
    if (line.isMate) {
      return `M${Math.abs(line.scoreNormalized)}`;
    }
    const val = line.scoreNormalized / 100;
    return val > 0 ? `+${val.toFixed(2)}` : `${val.toFixed(2)}`;
  }

  function formatNps(nps: number) {
    if (nps >= 1_000_000) return `${(nps / 1_000_000).toFixed(2)} MN/s`;
    if (nps >= 1_000) return `${(nps / 1_000).toFixed(1)} kN/s`;
    return `${nps} N/s`;
  }

  function playLineFirstMove(line: AnalysisLine) {
    if (!line.firstMove || gameStore.boardMode !== 'Viewer') return;
    const { from, to, san } = line.firstMove;
    handleUserMove(gameStore, from, to, san).then(() => {
      if (gameStore.currentMove?.from === from && gameStore.currentMove?.to === to) {
        moveAudio(gameStore.currentMove);
      }
    });
  }
</script>

{#if engineStore?.enabled}
  <div class="engine-container" transition:slide={{ duration: 167 }}>
    <div class="controls">
      <CustomInputs
        type="number"
        label={uiText('Lines', 'Linhas')}
        icon={IconArrowSplit}
        value={config.analysisLines}
        min={1}
        max={5}
        onChange={(val: number) => (config.analysisLines = val)}
      />

      <CustomInputs
        type="number"
        label={uiText('Time', 'Tempo')}
        icon={IconSearchGear}
        value={config.analysisTime}
        min={1}
        max={300}
        onChange={(val: number) => (config.analysisTime = val)}
      />

      {#if topDepth > 0 || engineStore.nps > 0}
        <span class="engine-meta" title={uiText('Search depth and speed', 'Profundidade e velocidade da análise')}>
          {#if topDepth > 0}<span>d{topDepth}</span>{/if}
          {#if topDepth > 0 && engineStore.nps > 0}<span class="dot">·</span>{/if}
          {#if engineStore.nps > 0}<span>{formatNps(engineStore.nps)}</span>{/if}
        </span>
      {/if}
    </div>
    {#if engineStore.analysisLines.length > 0 || engineStore.enabled}
      <div class="lines">
        {#each Array(engineStore.multipv) as _, i}
          {@const line = engineStore.analysisLines[i]}

          {#if line}
            {@const tone = lineTone(line)}
            <button
              type="button"
              class="line clickable"
              title={uiText(`Play ${line.firstMove?.san ?? ''} — ${line.pvSan}`, `Jogar ${line.firstMove?.san ?? ''} — ${line.pvSan}`)}
              onclick={() => playLineFirstMove(line)}
            >
              <span class="eval {tone}">{formatScore(line)}</span>
              <span class="moves">{line.pvSan}</span>
            </button>
          {:else if gameStore.isCheckmate && i === 0}
            <div class="line">
              <span class="eval {checkmateWhiteWins ? 'white' : 'black'}">#</span>
              <span class="moves checkmate-msg" class:white-adv={checkmateWhiteWins}>
                {checkmateWhiteWins
                  ? uiText('White checkmates', 'Mate das brancas')
                  : uiText('Black checkmates', 'Mate das pretas')}
              </span>
            </div>
          {:else}
            {@const loadingText = engineStore.loading && i === 0 ? uiText('Starting…', 'Iniciando…') : ' '}
            <div class="line dummy-line">
              <span class="eval equal">&nbsp;</span>
              <span class="moves">{loadingText}</span>
            </div>
          {/if}
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style lang="scss">
  .engine-container {
    background: var(--surface-secondary);
    color: var(--text-primary);
    padding: 6px 8px;
    font-family: var(--font-ui);
    border-bottom: var(--border-thin);
  }

  .controls {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 10px;
    margin-bottom: 6px;
    font-size: 0.8rem;
  }

  .engine-meta {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 0.74rem;
    font-variant-numeric: tabular-nums;
    color: var(--text-muted);
    .dot {
      opacity: 0.6;
    }
  }

  .lines {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .line {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 3px 4px;
    border: none;
    border-radius: 4px;
    background: transparent;
    color: inherit;
    font: inherit;
    font-size: 0.82rem;
    text-align: start;
    min-height: 24px;
    box-sizing: border-box;

    &.clickable {
      cursor: pointer;
      transition: background-color 110ms #{$ease-fluent};

      @include can-hover {
        &:hover {
          background: var(--chip-bg);
        }
      }

      &:focus-visible {
        @include focus-ring;
      }
    }
  }

  .eval {
    flex-shrink: 0;
    min-width: 3.3rem;
    padding: 1px 5px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 0.78rem;
    font-variant-numeric: tabular-nums;
    text-align: center;
    background: var(--chip-bg);

    &.white {
      color: var(--pass-text);
    }
    &.black {
      color: var(--fail-text);
    }
    &.equal {
      color: var(--text-soft);
    }
  }

  .moves {
    color: var(--text-soft);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;

    &.checkmate-msg {
      font-weight: 600;
      color: var(--fail-text);

      &.white-adv {
        color: var(--pass-text);
      }
    }
  }
</style>
