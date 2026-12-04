<script lang="ts">
  import IconCheck from '~icons/material-symbols/check-circle-outline';
  import IconHint from '~icons/material-symbols/lightbulb-outline';
  import IconRetry from '~icons/material-symbols/replay';
  import IconMove from '~icons/material-symbols/chess-knight';
  import type { GameStore } from '$stores/gameStore.svelte';
  import { uiText } from '$utils/configs/language';
  import { SIDE_LABELS, classifyPuzzle } from '$features/chessJs/puzzlePrompt';

  let { game, compact = false }: { game: GameStore; compact?: boolean } = $props();
  const score = $derived(game.puzzleScore);
  const limit = $derived(game.cardMistakeLimit);
  // Runs once per card load (never on every move or mistake)
  const classification = $derived(
    classifyPuzzle({
      rootGame: game.rootGame,
      startFen: game.startFen,
      boardMode: game.boardMode,
      playerColor: game.playerColor,
    }),
  );
  const sideLabel = $derived(
    SIDE_LABELS[game.boardMode === 'Study' ? game.turn : (game.playerColor === 'white' ? 'w' : 'b')],
  );
  const promptText = $derived(uiText(classification.prompt.en, classification.prompt.pt));
  const state = $derived.by(() => {
    if (score === 'assisted') return {
      icon: IconHint,
      title: uiText('Solved with help', 'Resolvido com ajuda'),
      detail: uiText('Choose Again to try without a hint.', 'Marque Errei para tentar sem dica.'),
      isPrompt: false,
    };
    if (score === 'fail') return {
      icon: IconRetry,
      title: limit !== undefined && game.mistakesThisCard > limit
        ? uiText('Mistake limit exceeded', 'Limite de erros excedido')
        : uiText('Try again', 'Repita o cartão'),
      detail: uiText('Choose Again to review this card.', 'Marque Errei para revisar este cartão.'),
      isPrompt: false,
    };
    if (score === 'pass' || score === 'perfect') return {
      icon: IconCheck,
      title: uiText('Solved', 'Resolvido'),
      detail: '',
      isPrompt: false,
    };
    if (game.boardMode === 'Viewer') return {
      icon: IconRetry,
      title: uiText('Answer revealed', 'Resposta revelada'),
      detail: uiText('Choose Again to try the puzzle.', 'Marque Errei para tentar o exercício novamente.'),
      isPrompt: false,
    };
    if (game.isRefuting || game.wrongMove) return {
      icon: IconRetry,
      title: uiText('Incorrect move', 'Lance incorreto'),
      detail: uiText('Try another move.', 'Tente outro lance.'),
      isPrompt: false,
    };
    if (game.usedHint) return {
      icon: IconHint,
      title: uiText('Hint used', 'Dica usada'),
      detail: promptText,
      isPrompt: true,
    };
    return {
      icon: IconMove,
      title: uiText(sideLabel.en, sideLabel.pt),
      detail: promptText,
      isPrompt: true,
    };
  });
  const visible = $derived(
    compact ? !!score || limit !== undefined :
      (game.boardMode === 'Puzzle' || game.boardMode === 'Study' ||
        (game.boardMode === 'Viewer' && (!!score || game.usedHint || game.mistakesThisCard > 0))),
  );
</script>

{#if visible}
  <section class="review-status" class:compact data-score={score} aria-label={uiText('Puzzle attempt', 'Tentativa')}>
    <div class="headline" role="status">
      {#if compact && !score && limit !== undefined}
        <span>{uiText('Mistakes', 'Erros')} <strong>{game.mistakesThisCard}/{limit}</strong></span>
      {:else}
      <span class="state-icon"><state.icon /></span>
      <div>
        <strong>{state.title}</strong>
        {#if state.detail && !compact}<p class:prompt={state.isPrompt}>{state.detail}</p>{/if}
      </div>
      {/if}
    </div>
    {#if !compact && (limit !== undefined || game.mistakesThisCard > 0 || game.usedHint)}
      <div class="metrics">
        {#if limit !== undefined || game.mistakesThisCard > 0}
          <span>{uiText('Mistakes', 'Erros')} <strong>{game.mistakesThisCard}{limit === undefined ? '' : `/${limit}`}</strong></span>
        {/if}
        {#if game.usedHint}<span>{uiText('Hint used', 'Dica usada')}</span>{/if}
      </div>
    {/if}
  </section>
{/if}

<style>
  .review-status {
    --result-color: var(--text-primary);
    display: grid;
    gap: 10px;
    padding: 11px 12px;
    margin: 8px 12px 12px;
    border: 1px solid var(--line-soft);
    border-inline-start: 3px solid var(--result-color);
    border-radius: 7px;
    color: var(--text-primary);
    background: var(--surface-secondary);
    text-align: start;
  }
  [data-score="pass"], [data-score="perfect"] { --result-color: var(--pass-text) }
  [data-score="assisted"] { --result-color: var(--status-assisted) }
  [data-score="fail"] { --result-color: var(--fail-text) }
  .headline { display: flex; align-items: flex-start; gap: 8px; font-size: .9rem; line-height: 1.35 }
  .headline strong, .state-icon { color: var(--result-color) }
  .state-icon { display: flex; margin-top: 1px; font-size: 1rem }
  p { margin: 3px 0 0; font-size: .8rem; color: var(--text-soft) }
  p.prompt { margin-top: 4px; font-size: .83rem; line-height: 1.4; color: var(--text-primary); opacity: .9 }
  .metrics { display: flex; flex-wrap: wrap; gap: 5px 12px; padding-top: 7px; border-top: 1px solid var(--line-soft); color: var(--text-soft); font-size: .78rem }
  .metrics strong { margin-inline-start: .22em; color: var(--text-primary); font-variant-numeric: tabular-nums }
  .compact { margin: 0; padding: 5px 8px }
  .compact .headline { font-size: .76rem }
</style>
