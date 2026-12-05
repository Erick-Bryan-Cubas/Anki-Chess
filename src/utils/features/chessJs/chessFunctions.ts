import type { Key } from '@lichess-org/chessground/types';
import type { Move, Square, Color } from 'chess.js';
import { Chess, SQUARES } from 'chess.js';
import type { CustomPgnMove } from '$Types/ChessStructs';

export type MoveInput =
  | string
  | { from: Square; to: Square; promotion?: string };

// --- type guards ---

// chess.js Square doesn't include a0
export function isSquare(key: Key): key is Square {
  return key !== 'a0';
}

// --- Utility ---

export function getTurnFromFen(fen: string): Color {
  // Split by space and take the second element (index 1)
  // FEN format: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
  return fen.split(' ')[1] as Color;
}

// --- PGN State & Puzzle Logic ---

export function areMovesEqual(
  move1: Move | CustomPgnMove | null,
  move2: Move | CustomPgnMove | null,
): boolean {
  // Check for null or undefined moves
  if (!move1 || !move2) {
    return false;
  }

  return move1.before === move2.before && move1.after === move2.after;
}

export function getLegalMove(moveInput: MoveInput, fen: string): Move | null {
  try {
    const tempChess = new Chess(fen);
    const res = tempChess.move(moveInput);
    if (!res) return null;
    if (typeof moveInput !== 'string') {
      // Keep strict promotion checking: promotion moves require a promotion piece, non-promotions must not pass one
      if (Boolean(moveInput.promotion) !== Boolean(res.promotion)) return null;
    }
    return res;
  } catch {
    return null;
  }
}

export function isMoveLegal(moveInput: MoveInput, fen: string): boolean {
  return getLegalMove(moveInput, fen) !== null;
}

export function isPromotion(orig: Square, dest: Square, fen: string): boolean {
  if (SQUARES.includes(orig)) {
    const tempChess = new Chess(fen);
    const piece = tempChess.get(orig);
    if (!piece || piece.type !== 'p') {
      return false;
    }

    // check if the dest is back rank
    const rank = dest.charAt(1);
    if (piece.color === 'w' && rank === '8') return true;
    if (piece.color === 'b' && rank === '1') return true;
  } else {
    console.warn('Invalid square passed:', orig, dest);
  }
  return false;
}

let cachedDestsFen = '';
let cachedDestsMap: Map<Square, Square[]> | null = null;

/**
 * Maps valid legal move destinations (cached for the active FEN).
 */
export function toDests(fen: string): Map<Square, Square[]> {
  if (fen === cachedDestsFen && cachedDestsMap) {
    return cachedDestsMap;
  }
  const dests = new Map<Square, Square[]>();
  const tempChess = new Chess(fen);
  for (const s of SQUARES) {
    const piece = tempChess.get(s);
    if (!piece || piece.color !== tempChess.turn()) continue;
    const ms = tempChess.moves({ square: s, verbose: true });
    if (ms.length) {
      dests.set(
        s,
        ms.map((m) => m.to),
      );
    }
  }
  cachedDestsFen = fen;
  cachedDestsMap = dests;
  return dests;
}
