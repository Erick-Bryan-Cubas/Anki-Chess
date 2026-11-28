import type { UserConfigOpts } from '$Types/UserConfig';

declare global {
  interface Window {
    mountChess?: () => void;
    ANKI_CHESS_FORK_REVIEWER?: boolean;
    ANKI_CHESS_BOARD_THEMES?: unknown;
    ANKI_CHESS_LANGUAGE?: string;
    USER_CONFIG?: Partial<UserConfigOpts>;
    CARD_CONFIG?: {
      modelName: string;
      cardName: string;
    };
    updateChessMode?: (mode: string) => void;
    updateRawPgn?: (pgn: string) => void;
  }
  const showAnswer: () => void | any;
  const AnkiDroidJS: () => void | any;
  const showAnswer: () => void | any;
  const pycmd: (command: string, callback?: (response: unknown) => void) => void;
}

export {};
