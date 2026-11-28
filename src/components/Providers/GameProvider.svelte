<script lang="ts">
  import type { UserConfigOpts } from '$Types/UserConfig';
  import type { BoardModes } from '$Types/ChessStructs';

  import { setContext, onDestroy, type Snippet } from 'svelte';
  import { DEFAULT_POSITION } from 'chess.js';

  import { GameStore } from '$stores/gameStore.svelte';
  import { EngineStore } from '$stores/engineStore.svelte';
  import { TimerStore } from '$stores/timerStore.svelte';
  import { userConfig } from '$stores/userConfig.svelte';
  import defaultConfig from '$anki/default_config.json';
  import { isFen } from '$features/pgn/pgnParsing';

  let {
    rawPgn,
    boardMode,
    configOverride = null,
    persist = true,
    reviewMistakeLimit,
    children,
  }: {
    rawPgn: string;
    boardMode: BoardModes; // Or your BoardModes type
    configOverride?: Partial<UserConfigOpts> | null;
    persist?: boolean;
    reviewMistakeLimit?: number | null;
    children: Snippet<[GameStore]>;
  } = $props();

  /*
   * Set Board Modes
   */

  const getPgn = $derived(rawPgn ?? DEFAULT_POSITION);
  const getBoardMode = $derived.by(() => {
    let currentMode = boardMode;
    // --- Study mode ---
    const isStudy = currentMode === 'Puzzle' && userConfig.opts.playBothSides;
    if (isStudy) currentMode = 'Study';

    const isAi = currentMode !== 'Viewer' && isFen(getPgn);
    if (isAi) currentMode = 'AI';
    return currentMode;
  });

  function getConfig() {
    return configOverride; // Reads the shared 'count'
  }

  if (!getConfig()) userConfig.refresh();
  const config = $derived.by(() => {
    if (!configOverride) return userConfig.opts;
    // Merge default userConfig with specific overrides
    return { ...defaultConfig, ...configOverride } as UserConfigOpts;
  });

  // Instantiate the stores
  const engineStore = new EngineStore(
    () => config,
    () => getBoardMode,
  );
  const timerStore = new TimerStore(() => config);
  const gameStore = new GameStore(
    () => getPgn,
    () => getBoardMode,
    () => config,
    () => persist,
    engineStore,
    timerStore,
    () => reviewMistakeLimit,
  );

  if (import.meta.env.DEV) {
    (window as any).gameStore = gameStore;
  }

  // Set Stores in context so child components can access them
  setContext('GAME_STORE', gameStore);
  setContext('ENGINE_STORE', engineStore);
  setContext('TIMER_STORE', timerStore);

  // Cleanup
  onDestroy(() => {
    gameStore.destroy();
    engineStore.destroy();
    timerStore.destroy();
  });
</script>

{@render children(gameStore)}

