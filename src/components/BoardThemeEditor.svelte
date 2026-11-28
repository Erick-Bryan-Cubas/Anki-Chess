<script lang="ts">
  import { Chessground } from '@lichess-org/chessground';
  import '@lichess-org/chessground/assets/chessground.base.css';
  import '$scss/_components/_chessground.scss';
  import { untrack } from 'svelte';
  import { addBoardTheme, boardPalette, boardThemes } from '$stores/boardThemes.svelte';
  import { userConfig } from '$stores/userConfig.svelte';
  import { uiText } from '$utils/configs/language';
  import { pieceSprites } from '$utils/toolkit/pieceSprites';

  let dialog: HTMLDialogElement;
  let name = $state('');
  let light = $state('#eaddca');
  let dark = $state('#9e7968');
  let error = $state('');
  let saving = $state(false);
  const sprite = $derived(pieceSprites[userConfig.opts.pieceTheme] ?? pieceSprites.merida);

  function sampleBoard(node: HTMLDivElement) {
    const board = Chessground(node, { viewOnly: true, drawable: { visible: false } });
    return { destroy: board.destroy };
  }

  $effect(() => {
    if (!boardThemes.editorOpen || dialog.open) return;
    const palette = untrack(() => boardPalette(userConfig.opts));
    name = '';
    light = palette.light;
    dark = palette.dark;
    error = '';
    dialog.showModal();
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      error = await addBoardTheme(name.trim(), { light, dark }, userConfig.opts) ?? '';
      if (!error) close();
    } finally {
      saving = false;
    }
  }

  function close() {
    boardThemes.editorOpen = false;
    dialog.close();
  }
</script>

<dialog
  class="board-theme-editor"
  bind:this={dialog}
  aria-labelledby="board-theme-editor-title"
  onclose={() => (boardThemes.editorOpen = false)}
  oncancel={(event) => { if (saving) event.preventDefault(); }}
>
  {#if boardThemes.editorOpen}
    <form onsubmit={save}>
      <h2 id="board-theme-editor-title">{uiText('New board theme', 'Novo tema de tabuleiro')}</h2>
      <div class="editor-body">
        <div class="editor-fields">
          <label>
            {uiText('Theme name', 'Nome do tema')}
            <input type="text" bind:value={name} maxlength="32" required disabled={saving} />
          </label>
          <div class="color-fields">
            <label>
              {uiText('Light squares', 'Casas claras')}
              <input type="color" bind:value={light} disabled={saving} />
            </label>
            <label>
              {uiText('Dark squares', 'Casas escuras')}
              <input type="color" bind:value={dark} disabled={saving} />
            </label>
          </div>
          <p>
            {uiText(
              'Save the card settings to use these colors on other devices.',
              'Salve os ajustes do cartão para usar as cores em outros dispositivos.',
            )}
          </p>
          {#if error}<p class="error" role="alert">{error}</p>{/if}
        </div>
        <div
          class="theme-sample"
          role="img"
          aria-label={uiText('Theme preview', 'Amostra do tema')}
          style:--board-light={light}
          style:--board-dark={dark}
          style:--theme-sprite={`url('${sprite}')`}
          use:sampleBoard
        ></div>
      </div>
      <footer>
        <button type="button" disabled={saving} onclick={close}>{uiText('Cancel', 'Cancelar')}</button>
        <button type="submit" class="primary" disabled={saving}>{uiText('Save and apply', 'Salvar e aplicar')}</button>
      </footer>
    </form>
  {/if}
</dialog>

<style>
  dialog {
    width: min(510px, calc(100vw - 36px));
    max-height: calc(100dvh - 24px);
    padding: 0;
    border: 1px solid var(--surface-hover);
    border-radius: 12px;
    background: var(--surface-secondary);
    color: var(--text-primary);
    font: .9rem var(--font-ui);
    box-shadow: 0 16px 64px #0006;
  }
  dialog::backdrop { background: #13191bbb }
  form { padding: 18px 20px }
  h2 { font-size: 1.22rem; margin: 0 0 14px; text-align: start }
  .editor-body { display: grid; grid-template-columns: minmax(0, 1fr) minmax(120px, .9fr); align-items: start; gap: 18px }
  .editor-fields, label { display: grid; gap: 6px; text-align: start }
  .editor-fields { gap: 12px }
  .color-fields { display: grid; grid-template-columns: 1fr 1fr; gap: 9px }
  input, button {
    min-width: 0;
    min-height: 36px;
    box-sizing: border-box;
    border-radius: 6px;
    border: 1px solid var(--surface-hover);
    background: var(--surface-primary);
    color: var(--text-primary);
    font: inherit;
  }
  input { padding: 5px 9px; width: 100% }
  input[type="color"] { padding: 3px; cursor: pointer }
  p { margin: 0; line-height: 1.45; color: var(--text-soft); font-size: .83rem; text-align: start }
  .error { color: var(--fail-text) }
  .theme-sample {
    aspect-ratio: 1;
    border-radius: 5px;
    box-shadow: 0 0 0 1px var(--surface-hover);
    background: var(--board-light);
    overflow: hidden;
    pointer-events: none;
  }
  footer { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; margin-top: 16px }
  button { padding: 5px 12px; cursor: pointer }
  button:hover { border-color: var(--text-soft) }
  button:disabled { opacity: .55; cursor: wait }
  .primary { background: var(--interactive-button-active); color: white; border-color: transparent; font-weight: 650 }
  :focus-visible { outline: 2px solid var(--focus-ring); outline-offset: 2px }
  @media (max-width: 440px) {
    .editor-body { grid-template-columns: 1fr }
    .theme-sample { width: min(160px, 100%); justify-self: center }
  }
</style>
