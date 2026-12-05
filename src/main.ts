import type { BoardModes } from '$Types/ChessStructs';
import { mount, unmount } from 'svelte';
import App from './App.svelte';
import StructureApp from '$components/structure/StructureApp.svelte';
import { isStructurePgn } from '$features/structure/structure';
import TemplateConfig from '$components/TemplateConfig.svelte';
import HelpWrapper from '$components/HelpWrapper.svelte';
import '$scss/app.scss';
import { devPgn, devBoardMode, devText } from '$configs/defaults';
import { perfMark, perfReset } from '$utils/perf';
import { userConfig } from '$stores/userConfig.svelte';

/*
 * Anki desktop keeps its webview for the whole review and replaces the card's HTML on each
 * side of each card, running this script again: the card shown before is gone from the
 * page, but its app was never unmounted. Its listeners (the arrow keys), timers, observers
 * and Stockfish analysis kept running, and its DOM in memory, card after card. The card
 * before is unmounted when a new one mounts, by the script (and Svelte) that mounted it.
 * One still on the page (another webview, a retained DOM) stays.
 */
const unmountPrevious = () => {
  const previous = window.__ankiChessPrevious;
  if (!previous || previous.target.isConnected) return;
  window.__ankiChessPrevious = undefined;
  try {
    previous.unmount();
  } catch (e) {
    console.warn('AnkiChess: could not unmount the card before', e);
  }
};

// The logic to mount the app
const mountApp = () => {
  const target = document.getElementById('chessRs-root');
  if (!target) return;

  // Prevent double mounting on the EXACT same element
  if (target.hasAttribute('data-mounted')) {
      // Retained DOM: If the answer marker is here, ensure UI updates
      if (document.getElementById('chessRs-isAnswer') && window.updateChessMode) {
          window.updateChessMode('Viewer');
      }
      return;
  }
  target.setAttribute('data-mounted', 'true');
  perfReset();
  perfMark('mount-start');

  // Check if we are in the Python Addon Settings Webview
  if (target.getAttribute('data-mode') === 'addon-settings') {
    mount(TemplateConfig, { target });
    return;
  }

  if (target.getAttribute('data-mode') === 'addon-about') {
    mount(HelpWrapper, {
      target,
      props: { isHelpOpen: true, isStandalone: true }
    });
    return;
  }

  const textDiv = document.getElementById('anki-textField');
  const pgnDiv = document.getElementById('anki-pgn');

  let pgnContent = pgnDiv ? pgnDiv.textContent?.trim() : devPgn;

  // --- Check for the answer side marker (anki) ---
  const isAnswerSide = document.getElementById('chessRs-isAnswer') !== null;

  let boardMode: BoardModes = import.meta.env.DEV
    ? devBoardMode
    : (isAnswerSide ? 'Viewer' : (target.getAttribute('data-boardMode') as BoardModes));

  const userTextFromAnki = import.meta.env.DEV ? devText : (textDiv?.innerHTML ?? '');

  unmountPrevious();
  userConfig.refresh();

  // A pawn structure (a FEN with no moves) is rebuilt on its own board, without chess.js
  const app = mount(isStructurePgn(pgnContent) ? StructureApp : App, {
    target,
    props: {
      rawPgn: pgnContent,
      boardMode: boardMode,
      userText: userTextFromAnki,
    },
  });
  window.__ankiChessPrevious = { target, unmount: () => unmount(app) };
  perfMark('mount-end');
};

// Expose the function globally so Anki can call it
window.mountChess = mountApp;

// Anki will handle mounting after reading user config
if (document.getElementById('chessRs-root')) mountApp();
