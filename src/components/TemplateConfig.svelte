<script lang="ts">
  import { slide } from 'svelte/transition';
  import { userConfig } from '$stores/userConfig.svelte';
  import { getMenuData } from '$utils/configs/menu';
  import CustomInputs from '$components/uiUtility/CustomInputs.svelte';
  import type { MenuItem } from '$components/uiUtility/Dropdown.svelte';
  import type { UserConfigOpts } from '$Types/UserConfig';
  import defaultConfig from '$anki/default_config.json';
  import { forkCommand, type SaveResult } from '$anki/forkBridge';
  import { uiText } from '$utils/configs/language';
  import BoardThemeEditor from '$components/BoardThemeEditor.svelte';

  import IconAdd from '~icons/material-symbols/add';
  import IconDelete from '~icons/material-symbols/delete';
  import IconSave from '~icons/material-symbols/save';
  import IconClose from '~icons/material-symbols/close';
  import IconSearch from '~icons/material-symbols/search';
  import IconCopy from '~icons/material-symbols/content-copy';

  let { onClose }: { onClose?: () => void } = $props();

  type ManagedModel = {
    modelName: string;
    cards: { cardName: string; config: UserConfigOpts }[];
  };

  // 1. Load Data
  const managerWindow = window as Window & { __ADDON_STATE__?: ManagedModel[] };
  let models = $state(managerWindow.__ADDON_STATE__ ?? []);
  let activeModelIdx = $state(0);
  let activeCardIdx = $state(0);
  let pending = $state(false);
  let saved = $state(false);
  let query = $state('');
  let initialPayloadJSON = $state(JSON.stringify(models));
  let copyDialog: HTMLDialogElement;
  let copyTarget = $state('');
  let includeMode = $state(false);

  let activeModel = $derived(models[activeModelIdx]);
  let activeCard = $derived(activeModel?.cards[activeCardIdx]);

  // Derive the complete current state dynamically, injecting the active config
  let currentPayloadJSON = $derived.by(() => {
    if (models.length === 0) return "[]";
    const snapshot = structuredClone($state.snapshot(models));
    if (snapshot[activeModelIdx] && snapshot[activeModelIdx].cards[activeCardIdx]) {
      snapshot[activeModelIdx].cards[activeCardIdx].config = $state.snapshot(userConfig.opts);
    }
    return JSON.stringify(snapshot);
  });

  let hasChanges = $derived(currentPayloadJSON !== initialPayloadJSON);

  $effect(() => {
    if (activeCard) {
      userConfig.opts = { ...activeCard.config };
    }
  });

  function switchCard(newModelIdx: number, newCardIdx: number) {
    if (activeCard) {
      activeCard.config = $state.snapshot(userConfig.opts);
    }
    activeModelIdx = newModelIdx;
    activeCardIdx = newCardIdx;
  }

  // 2. Fetch Menu Layout
  let fullMenu = $derived.by(() => getMenuData(() => {}));
  let sidebarTabs = $derived.by(() => fullMenu.filter((item) => item.children));

  let activeTabId = $state('puzzle');
  let activeTab = $derived(sidebarTabs.find((tab) => tab.id === activeTabId) || sidebarTabs[0]);
  const normalize = (text: string) => text.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
  let words = $derived(normalize(query.trim()).split(/\s+/).filter(Boolean));
  let found = $derived.by(() =>
    sidebarTabs.map((tab) => ({
      label: tab.label,
      items: (tab.children ?? []).filter((item) => {
        if (!item?.label) return false;
        const haystack = normalize(`${tab.label} ${item.label} ${item.tooltip ?? ''}`);
        return words.every((word) => haystack.includes(word));
      }),
    })).filter((group) => group.items.length),
  );

  // 3. Select Option Builders
  let modelOptions = $derived.by(() => {
    return models.map((m, i) => ({
      label: m.modelName,
      value: i
    }));
  });

  let cardOptions = $derived.by(() => {
    if (!activeModel) return [];
    return activeModel.cards.map((c, i) => ({
      label: c.cardName,
      value: i
    }));
  });
  const copyGroups = $derived(models.map((model, modelIndex) => ({
    label: model.modelName,
    cards: model.cards.map((card, cardIndex) => ({
      label: card.cardName,
      key: `${modelIndex}:${cardIndex}`,
    })).filter((card) => card.key !== `${activeModelIdx}:${activeCardIdx}`),
  })).filter((group) => group.cards.length));

  // --- Handlers ---
  function openCopyDialog() {
    copyTarget = '';
    includeMode = false;
    copyDialog.showModal();
  }

  function copySettings(event: SubmitEvent) {
    event.preventDefault();
    const [modelIndex, cardIndex] = copyTarget.split(':').map(Number);
    const destination = models[modelIndex]?.cards[cardIndex];
    if (!destination || !activeCard || (modelIndex === activeModelIdx && cardIndex === activeCardIdx)) return;

    const source = $state.snapshot(userConfig.opts);
    // Only copy managed settings. Existing templates can also have custom config keys.
    const keys = Object.keys(defaultConfig) as (keyof UserConfigOpts)[];
    const selectedKeys = includeMode ? keys : keys.filter((key) => key !== 'flipBoard' && key !== 'playBothSides');
    const settings = Object.fromEntries(selectedKeys.map((key) => [key, source[key] ?? defaultConfig[key]]));
    destination.config = { ...destination.config, ...settings };
    switchCard(modelIndex, cardIndex);
    copyDialog.close();
  }

  function updateBaselineStructure(action: string, name?: string) {
    let baseline = JSON.parse(initialPayloadJSON);

    switch(action) {
      case 'addModel':
        baseline.push({ modelName: name, cards: [{ cardName: 'Card 1', config: structuredClone(defaultConfig) }] });
        break;
      case 'addCard':
        if (baseline[activeModelIdx]) {
          baseline[activeModelIdx].cards.push({ cardName: name, config: $state.snapshot(userConfig.opts) });
        }
        break;
      case 'deleteModel':
        baseline.splice(activeModelIdx, 1);
        break;
      case 'deleteCard':
        if (baseline[activeModelIdx]) {
          baseline[activeModelIdx].cards.splice(activeCardIdx, 1);
        }
        break;
    }

    initialPayloadJSON = JSON.stringify(baseline);
  }

  async function send(command: string, payload: unknown) {
    if (onClose) return true;
    pending = true;
    const result = await forkCommand<SaveResult>(command, payload);
    pending = false;
    if (result && !result.error) return true;
    alert(result?.error ?? uiText('Could not update AnkiChess templates.', 'Não foi possível atualizar os modelos do AnkiChess.'));
    return false;
  }

  async function handleNewModel() {
    const name = prompt(uiText('Name of the new note type', 'Nome do novo tipo de nota'), models.length ? '' : 'AnkiChess')?.trim();
    if (name) {
      if (!await send('createNoteType', { modelName: name })) return;

      updateBaselineStructure('addModel', name);

      models.push({ modelName: name, cards: [{ cardName: 'Card 1', config: structuredClone(defaultConfig) }] });
      switchCard(models.length - 1, 0);
    }
  }

  async function handleNewCard() {
    const name = prompt(uiText('Name of the new card template', 'Nome do novo modelo de cartão'))?.trim();
    if (name && activeModel) {
      const config = $state.snapshot(userConfig.opts);
      if (!await send('addCard', { modelName: activeModel.modelName, cardName: name, config })) return;

      updateBaselineStructure('addCard', name);

      activeModel.cards.push({ cardName: name, config });
      switchCard(activeModelIdx, activeModel.cards.length - 1);
    }
  }

  async function handleDeleteModel() {
    if (confirm(uiText(
      `Delete the note type “${activeModel.modelName}”?\n\nThis will delete all Anki notes of this type.`,
      `Excluir o tipo de nota “${activeModel.modelName}”?\n\nTodas as notas desse tipo serão excluídas do Anki.`,
    ))) {
      if (!await send('deleteModel', { modelName: activeModel.modelName })) return;

      updateBaselineStructure('deleteModel');

      models.splice(activeModelIdx, 1);
      activeModelIdx = 0;
      activeCardIdx = 0;
    }
  }

  async function handleDeleteCard() {
    if (confirm(uiText(
      `Delete the card template “${activeCard.cardName}”?`,
      `Excluir o modelo de cartão “${activeCard.cardName}”?`,
    ))) {
      if (!await send('deleteCard', { modelName: activeModel.modelName, cardName: activeCard.cardName })) return;

      updateBaselineStructure('deleteCard');

      activeModel.cards.splice(activeCardIdx, 1);
      activeCardIdx = 0;
    }
  }

  async function saveToAnki() {
     if (activeCard) {
        activeCard.config = $state.snapshot(userConfig.opts);
     }

     const payload = $state.snapshot(models);
     if (await send('saveAll', payload)) {
        initialPayloadJSON = JSON.stringify(payload);
        saved = true;
     }
  }
</script>

<BoardThemeEditor />

<dialog class="copy-dialog" bind:this={copyDialog} aria-labelledby="copy-dialog-title">
  <form onsubmit={copySettings}>
    <h2 id="copy-dialog-title">{uiText('Copy settings', 'Copiar ajustes')}</h2>
    {#if activeModel && activeCard}
      <p>{uiText('From', 'Origem')} <strong>{activeModel.modelName} · {activeCard.cardName}</strong></p>
    {/if}
    <label class="copy-destination">
      {uiText('Destination card', 'Cartão de destino')}
      <select bind:value={copyTarget} required>
        <option value="" disabled>{uiText('Choose a card', 'Escolha um cartão')}</option>
        {#each copyGroups as group}
          <optgroup label={group.label}>
            {#each group.cards as card (card.key)}
              <option value={card.key}>{card.label}</option>
            {/each}
          </optgroup>
        {/each}
      </select>
    </label>
    <label class="copy-mode">
      <input type="checkbox" bind:checked={includeMode}>
      {uiText('Include side to play and study mode', 'Incluir lado a jogar e modo de estudo')}
    </label>
    <p>{uiText('Review the destination and select Save to keep the copied settings.', 'Revise o destino e clique em Salvar para gravar os ajustes.')}</p>
    <footer>
      <button type="button" onclick={() => copyDialog.close()}>{uiText('Cancel', 'Cancelar')}</button>
      <button type="submit" class="confirm-copy" disabled={!copyTarget}>{uiText('Copy settings', 'Copiar ajustes')}</button>
    </footer>
  </form>
</dialog>

<div class="addon-layout" inert={pending}>
  <header class="header-bar">
    <div class="header-left">
      <h2>{uiText('Templates', 'Modelos de cartão')}</h2>
    </div>

    {#if models.length > 0}
      <div class="selectors">
        <div class="control-group">
          <CustomInputs
            type="select"
            label={uiText('Type', 'Tipo de nota')}
            value={activeModelIdx}
            onChange={(val) => { if (typeof val === 'number') switchCard(val, 0); }}
            options={modelOptions}
            width="200px"
          />
          <button class="icon-action" onclick={handleNewModel} title={uiText('New note type', 'Adicionar tipo de nota')}><IconAdd /></button>
          <button class="icon-action danger" onclick={handleDeleteModel} disabled={models.length <= 1} title={uiText('Delete note type', 'Excluir tipo de nota')}><IconDelete /></button>
        </div>

        <div class="control-group">
          <CustomInputs
            type="select"
            label={uiText('Card', 'Cartão')}
            value={activeCardIdx}
            onChange={(val) => { if (typeof val === 'number') switchCard(activeModelIdx, val); }}
            options={cardOptions}
            width="200px"
          />
          <button class="icon-action" onclick={handleNewCard} title={uiText('New card template', 'Adicionar modelo de cartão')}><IconAdd /></button>
          <button class="icon-action danger" onclick={handleDeleteCard} disabled={activeModel?.cards.length <= 1} title={uiText('Delete card template', 'Excluir modelo de cartão')}><IconDelete /></button>
        </div>
      </div>
    {:else}
      <button class="icon-action" onclick={handleNewModel} title={uiText('New note type', 'Adicionar tipo de nota')}><IconAdd /></button>
      <span class="no-data center-absolute">{uiText('No AnkiChess note types found.', 'Nenhum tipo de nota do AnkiChess encontrado.')}</span>
    {/if}


    <div class="header-right">
      <button class="save-btn" onclick={saveToAnki} disabled={models.length === 0 || !hasChanges}>
        <IconSave /> {uiText('Save', 'Salvar')}
      </button>

      <!-- DEV MODE ONLY EXIT BUTTON -->
      {#if onClose}
        <button class="dev-close-btn" onclick={onClose} title={uiText('Close', 'Fechar')}>
          <IconClose />
        </button>
      {/if}
    </div>
  </header>

  <div class="find-bar">
    <label class="settings-search">
      <IconSearch />
      <input
        type="search"
        aria-label={uiText('Search settings', 'Buscar ajustes')}
        placeholder={uiText('Search settings', 'Buscar ajustes')}
        bind:value={query}
      >
    </label>
    <span class="save-state" role="status">
      {#if hasChanges}{uiText('Unsaved changes', 'Alterações por salvar')}
      {:else if saved}{uiText('Changes saved', 'Alterações salvas')}{/if}
    </span>
    <button class="copy-open" type="button" onclick={openCopyDialog} disabled={!activeCard || !copyGroups.length}>
      <IconCopy /> {uiText('Copy settings…', 'Copiar ajustes…')}
    </button>
  </div>

  <div class="main-body">
    <nav class="sidebar" aria-label={uiText('Settings sections', 'Seções de ajustes')}>
      {#each sidebarTabs as tab}
        <button
          class="tab-btn"
          class:active={!words.length && activeTab?.id === tab.id}
          onclick={() => { activeTabId = tab.id ?? ''; query = ''; }}
        >
          {#if tab.icon}
            <span class="tab-icon">
              {#if typeof tab.icon === 'string'}
                 <span class="material-symbols-sharp">{tab.icon}</span>
              {:else}
                 <tab.icon />
              {/if}
            </span>
          {/if}
          <span class="tab-label">{tab.label}</span>
        </button>
      {/each}
    </nav>

    <main class="content-area">
      {#if words.length}
        {#each found as group (group.label)}
          {@render settingsGroup(group.label, group.items)}
        {:else}
          <p class="no-results">{uiText('No settings found.', 'Nenhum ajuste encontrado.')}</p>
        {/each}
      {:else if activeTab?.children}
        {@render settingsGroup(activeTab.label, activeTab.children)}
      {/if}
    </main>
  </div>
</div>

{#snippet settingsGroup(label: string | undefined, items: MenuItem[])}
  <section class="settings-group">
    <h3 class="section-title">{label}</h3>
    <div class="settings-list">
              {#each items as item}
                {#if item.type === 'separator'}
                    <div class="separator"></div>
                {:else if item}
                    <div
                      class="setting-row"
                      class:sub-item={item.indent}
                      transition:slide={{ duration: 250 }}
                    >
                      <div class="setting-info">
                        <span class="setting-label">{item.label}</span>
                        {#if item.tooltip}<span class="setting-desc">{item.tooltip}</span>{/if}
                      </div>
                      <div class="setting-control">
                        <CustomInputs
                          type={item.type as "number" | "select" | "toggle"}
                          ariaLabel={item.label}
                          value={item.type === 'toggle' ? item.checked : item.value}
                          onChange={item.type === 'toggle' ? item.onToggle : item.onChange}
                          options={item.options}
                          min={item.min} max={item.max} step={item.step}
                        />
                      </div>
                    </div>
                {/if}
              {/each}
    </div>
  </section>
{/snippet}

<style lang="scss">
  .addon-layout {
    display: flex;
    flex-direction: column;
    height: 100%;
    width: 100%;
    background: var(--surface-primary);
    color: var(--text-primary);
    font-family: var(--font-ui);
  }

  /* --- HEADER --- */
  .header-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem; /* Ensures the middle section doesn't crash into the title/buttons */
    padding: 0.8rem 1rem;
    background: var(--surface-secondary);
    border-bottom: 1px solid var(--surface-hover);
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    z-index: 10;

    .header-left, .header-right {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      min-width: 0;
    }

    h2 {
      margin: 0;
      font-size: 1.2rem;
      font-weight: 600;
      color: var(--text-primary);
    }

    .control-group {
      display: flex;
      align-items: center;
      gap: 0.2rem;
    }

    .icon-action {
      all: unset;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0.2rem;
      border-radius: var(--border-radius-global);
      cursor: pointer;
      color: var(--text-muted);
      transition: background 0.1s, color 0.1s;
      font-size: 1.1rem;

      &:hover:not(:disabled) {
        background: var(--surface-hover);
        color: var(--text-primary);
      }

      &.danger:hover:not(:disabled) {
        color: var(--status-fail);
      }

      &:disabled {
        opacity: 0.3;
        cursor: not-allowed;
      }
    }

    .selectors {
      flex: 1; /* Take up all available unused space */
      display: flex;
      justify-content: center;
      align-items: center;
      gap: 0.5rem;
      background: var(--surface-primary);
      padding: 0.2rem 0.5rem;
      border-radius: var(--border-radius-global);
      border: var(--border-thin);
    }

    /* EMPTY STATE */
    .center-absolute {
      flex: 1;
      text-align: center;
      color: var(--text-muted);
    }

    .save-btn {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      background: var(--status-pass);
      color: white;
      border: none;
      padding: 0.6rem 1.2rem;
      border-radius: var(--border-radius-global);
      cursor: pointer;
      font-weight: bold;
      font-size: 0.95rem;
      transition: opacity 0.2s;

      &:hover:not(:disabled) { opacity: 0.9; }
      &:disabled { opacity: 0.5; cursor: not-allowed; }
    }

    .dev-close-btn {
      all: unset;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--status-fail);
      color: white;
      border-radius: 50%;
      width: 35px;
      height: 35px;
      cursor: pointer;
      font-size: 1.2rem;

      &:hover { opacity: 0.8; }
    }
  }

  .find-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px 16px;
    flex-wrap: wrap;
    padding: .57rem 1rem;
    border-bottom: 1px solid var(--line-soft);
    background: var(--surface-primary);
  }
  .settings-search {
    display: flex;
    align-items: center;
    gap: 6px;
    width: min(19rem, 100%);
    padding-inline: 9px;
    border: 1px solid var(--surface-hover);
    border-radius: 6px;
    background: var(--surface-secondary);
    color: var(--text-soft);
    box-sizing: border-box;
  }
  .settings-search:focus-within { outline: 2px solid var(--focus-ring); outline-offset: 1px }
  .settings-search input {
    flex: 1;
    min-width: 0;
    height: 33px;
    border: 0;
    outline: none;
    background: transparent;
    color: var(--text-primary);
    font: inherit;
    font-size: .9rem;
  }
  .settings-search input::placeholder, .save-state, .no-results { color: var(--text-soft) }
  .save-state { font-size: .8rem; margin-inline-start: auto }
  .copy-open, .copy-dialog button, .copy-dialog select {
    box-sizing: border-box;
    min-height: 35px;
    border: 1px solid var(--surface-hover);
    border-radius: 6px;
    padding: 5px 10px;
    color: var(--text-primary);
    background: var(--surface-secondary);
    font: inherit;
    font-size: .86rem;
  }
  .copy-open { display: inline-flex; align-items: center; gap: 6px }
  .copy-open:hover:not(:disabled), .copy-dialog button:hover:not(:disabled) { border-color: var(--text-soft) }
  .copy-open:focus-visible, .copy-dialog :focus-visible { outline: 2px solid var(--focus-ring); outline-offset: 2px }
  .copy-open:disabled, .copy-dialog button:disabled { opacity: .5 }
  .copy-dialog {
    box-sizing: border-box;
    width: min(430px, calc(100vw - 30px));
    padding: 18px 20px;
    border: 1px solid var(--surface-hover);
    border-radius: 10px;
    background: var(--surface-secondary);
    color: var(--text-primary);
    font: .9rem var(--font-ui);
  }
  .copy-dialog::backdrop { background: #13191bbb }
  .copy-dialog form, .copy-destination { display: grid; gap: 7px }
  .copy-dialog form { gap: 12px }
  .copy-dialog h2, .copy-dialog p { margin: 0 }
  .copy-dialog h2 { font-size: 1.15rem }
  .copy-dialog p { color: var(--text-soft); line-height: 1.4 }
  .copy-dialog strong { color: var(--text-primary); overflow-wrap: anywhere }
  .copy-dialog select { width: 100%; color-scheme: dark }
  .copy-mode { display: flex; align-items: center; gap: 6px }
  .copy-dialog footer { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px }
  .copy-dialog .confirm-copy { background: var(--interactive-button-active); color: white; border-color: transparent }

  /* --- BODY & SIDEBAR --- */
  .main-body {
    display: flex;
    flex: 1;
    overflow: hidden;
  }

  .sidebar {
    width: clamp(145px, 22vw, 200px);
    background: var(--surface-secondary);
    border-right: 1px solid var(--surface-hover);
    overflow-y: auto;
    padding: 1rem 0;

    .tab-btn {
      all: unset;
      box-sizing: border-box;
      width: 100%;
      padding: 0.8rem 1.5rem;
      display: flex;
      align-items: center;
      gap: 0.8rem;
      cursor: pointer;
      font-size: 0.95rem;
      transition: background 0.1s;
      color: var(--text-soft);

      .tab-icon {
        font-size: 1.2rem;
        display: flex;
      }

      &:hover {
        background: var(--surface-hover);
        color: var(--text-primary);
      }

      &.active {
        background: var(--surface-primary);
        border-left: 4px solid var(--status-pass);
        color: var(--text-primary);
        font-weight: 600;
        padding-left: calc(1.5rem - 4px); /* Prevent layout shift */
      }
    }
  }

  /* --- CONTENT AREA --- */
  .content-area {
    flex: 1;
    padding: 1.6rem clamp(1rem, 4vw, 2.7rem);
    overflow-y: auto;
    background: var(--surface-primary);
  }
  .settings-group + .settings-group { margin-top: 1.4rem }

  @media (max-width: 760px) {
    .header-bar { flex-wrap: wrap; gap: .55rem }
    .header-bar .selectors { flex: 1 0 100%; order: 3; flex-wrap: wrap; justify-content: start }
  }

  @media (max-width: 550px) {
    .main-body { flex-direction: column }
    .sidebar { display: flex; width: 100%; padding: 0; border-right: 0; overflow: auto }
    .sidebar .tab-btn { width: auto; white-space: nowrap; gap: .4rem; padding: .65rem }
    .sidebar .tab-btn.active { border-left: none; box-shadow: inset 0 -3px var(--status-pass) }
  }

  .settings-group {
    max-width: 800px;
    margin: 0 auto;

    .section-title {
      margin-top: 0;
      margin-bottom: 1.5rem;
      font-size: 1.5rem;
      border-bottom: 1px solid var(--surface-hover);
      padding-bottom: 0.5rem;
      color: var(--text-primary);
    }
  }

  .settings-list {
    display: flex;
    flex-direction: column;
  }

  .setting-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 1.2rem 0;

    /* Hide border if followed by a separator */
    &:has(+ .separator) {
      border-bottom: none;
    }

    /* If followed by an indented child, remove the border and tighten the gap */
    &:has(+ .sub-item) {
      padding-bottom: 1.5rem;
    }

    &:last-child {
      border-bottom: none;
    }

    /* Styles for the dependent child option */
    &.sub-item {
      padding-top: 0.4rem;
      padding-bottom: 0.8rem; /* Keep the bottom tight too */
      padding-left: 2rem;
      border-bottom: none; /* Sub-items shouldn't have bottom borders */
      position: relative;

      /* Optional: Add a subtle vertical line connecting it to the parent */
      &::before {
        content: '';
        position: absolute;
        left: 0.8rem;
        top: -0.8rem; /* Stretch up to the parent */
        bottom: 1.2rem;
        width: 2px;
        background: var(--surface-hover);
        border-radius: 2px;
      }

      /* If multiple sub-items are chained together, keep them tight */
      &:has(+ .sub-item) {
        border-bottom: none;
        padding-bottom: 0.4rem;
        &::before {
          bottom: -0.4rem; /* Stretch line down to the next child */
        }
      }
    }

    .setting-info {
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
      max-width: 70%;
    }

    .setting-label {
      font-weight: 600;
      font-size: 1rem;
    }

    .setting-desc {
      font-size: 0.85rem;
      color: var(--text-muted);
      line-height: 1.4;
    }

    .setting-control {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      min-width: 120px;
    }
  }

  .separator {
    height: 1px;
    /* Make the section break slightly more distinct than a standard row border */
    background: var(--text-muted);
    opacity: 0.3;
    margin: 1rem 0; /* Add nice breathing room between groups */
  }
</style>
