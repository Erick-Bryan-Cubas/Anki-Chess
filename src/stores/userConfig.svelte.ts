import type { UserConfigOpts } from '$Types/UserConfig';
import defaultConfig from '$anki/default_config.json';
import { updateAnkiChessTemplate, checkAnkiConnection, generateFrontHtml } from '$anki/ankiConnect';
import { forkCommand, type SaveResult } from '$anki/forkBridge';
import { copyToClipboard } from '$utils/toolkit/copyToClipboard';

export class UserConfig {
  opts = $state<UserConfigOpts>(this.#readConfigFromWindow());

  isAnkiConnect = $state(false);
  hasAddon = $state(false);
  #connectionChecked = false;

  lastSavedState = $state($state.snapshot(this.opts));

  constructor() {
    $effect.root(() => {
      // handle config changes
      $effect(() => {
        // Loop through options and update sessionStorage
        for (const [key, value] of Object.entries(this.opts)) {
          sessionStorage.setItem(this.#configKey(key), String(value));
        }
      });
    });
  }

  /*
   * GETTERS
   */

  get saveDue(): boolean {
    // A template saved before an option existed has no value for it: that means the default
    const saved: Partial<UserConfigOpts> = this.lastSavedState;
    const defaults = defaultConfig as unknown as UserConfigOpts;
    return (Object.keys(this.opts) as (keyof UserConfigOpts)[]).some(
      (key) => this.opts[key] !== (saved[key] ?? defaults[key]),
    );
  }

  // --- METHODS ---

  refresh() {
    // Force a re-read of window.USER_CONFIG and window.CARD_CONFIG
    this.opts = this.#readConfigFromWindow();

    // Update legacy state tracking
    if (typeof window !== 'undefined' && window.USER_CONFIG) {
      this.lastSavedState = { ...defaultConfig, ...window.USER_CONFIG };
    } else if (typeof window !== 'undefined') {
      this.lastSavedState = $state.snapshot(this.opts);
    }

    this.#checkConnections();
  }

  // --- PRIVATE METHODS ---

  // --- Centralized Config Reader ---
  #configKey(key: string) {
    return `${window.CARD_CONFIG?.modelName ?? ''}_${window.CARD_CONFIG?.cardName ?? ''}_${key}`;
  }

  #readConfigFromWindow(): UserConfigOpts {
    const newOpts: Partial<UserConfigOpts> = {};
    if (window.ANKI_CHESS_FORK_REVIEWER && window.CARD_CONFIG && window.USER_CONFIG) {
      const stamp = this.#configKey('templateConfig');
      const configured = JSON.stringify(window.USER_CONFIG);
      const previous = sessionStorage.getItem(stamp);
      if (previous !== null && previous !== configured) {
        // The template was saved elsewhere while this reviewer was open.
        for (const key of Object.keys(defaultConfig)) sessionStorage.removeItem(this.#configKey(key));
      }
      if (previous !== configured) sessionStorage.setItem(stamp, configured);
    }

    // We iterate over the default keys to ensure we grab everything
    (Object.keys(defaultConfig) as Array<keyof UserConfigOpts>).forEach((key) => {
      (newOpts as any)[key] = this.#getConfigValue(key);
    });

    return newOpts as UserConfigOpts;
  }

  #getConfigValue<K extends keyof UserConfigOpts>(key: K): UserConfigOpts[K] {
    const stored = sessionStorage.getItem(this.#configKey(key));
    const defaultValue = defaultConfig[key];
    if (stored !== null) {
      if (typeof defaultValue === 'string') return stored as UserConfigOpts[K];
      if (typeof defaultValue === 'boolean' && (stored === 'true' || stored === 'false')) {
        return (stored === 'true') as UserConfigOpts[K];
      }
      if (typeof defaultValue === 'number' && Number.isFinite(Number(stored))) {
        return Number(stored) as UserConfigOpts[K];
      }
    }

    return (window.USER_CONFIG?.[key] ?? defaultValue) as UserConfigOpts[K];
  }

  async #checkConnections() {
    const root = typeof document !== 'undefined' ? document.getElementById('chessRs-root') : null;
    if (root && root.getAttribute('data-mode') === 'addon-settings') {
      this.hasAddon = true; // We know the add-on is running
      return;               // Exit early! Do NOT fire the handshake here.
    }

    this.hasAddon = window.ANKI_CHESS_FORK_REVIEWER === true;
    if (this.hasAddon) {
      this.isAnkiConnect = false;
      this.#connectionChecked = true;
      return;
    }
    if (!this.#connectionChecked) {
      this.#connectionChecked = true;
      this.isAnkiConnect = await checkAnkiConnection();
    }
  }

  async save() {
    if (typeof window === 'undefined') return;

    const config = $state.snapshot(this.opts);
    if (this.hasAddon) {
      const result = await forkCommand<SaveResult>('saveConfig', { ...window.CARD_CONFIG, config });
      if (result && !result.error) {
        this.lastSavedState = config;
      } else {
        alert(result?.error ?? 'Could not save AnkiChess settings.');
      }
      return;
    }
    this.lastSavedState = config;

    // --- STRATEGY 2: AnkiConnect (Fallback) ---
    if (window.CARD_CONFIG && this.isAnkiConnect) {
      updateAnkiChessTemplate(
        window.CARD_CONFIG['modelName'],
        window.CARD_CONFIG['cardName'],
        this.lastSavedState,
      );
      return;
    }

    // --- STRATEGY 3: Clipboard (Mobile/Manual) ---
    console.warn('No connection found. Settings copied to clipboard.');
    const clipboardString = generateFrontHtml(this.lastSavedState);
    copyToClipboard(clipboardString);
  }
}

export const userConfig = new UserConfig();
