import { describe, expect, test } from 'vitest';
import { DEFAULT_POSITION } from 'chess.js';
import {
  areMovesEqual,
  getLegalMove,
  getTurnFromFen,
  isMoveLegal,
  isPromotion,
  toDests,
} from '$features/chessJs/chessFunctions';

const PROMOTION = '8/4P3/8/8/8/k7/8/K7 w - - 0 1';

describe('chess helpers', () => {
  test('read the side to move from the FEN', () => {
    expect(getTurnFromFen(DEFAULT_POSITION)).toBe('w');
    expect(getTurnFromFen('8/8/8/8/8/k7/8/K6R b - - 0 1')).toBe('b');
  });

  test('accept a legal move as SAN, LAN or a move object', () => {
    expect(isMoveLegal('e4', DEFAULT_POSITION)).toBe(true);
    expect(isMoveLegal('e2e4', DEFAULT_POSITION)).toBe(true);
    expect(isMoveLegal({ from: 'g1', to: 'f3' }, DEFAULT_POSITION)).toBe(true);
    expect(isMoveLegal('e5', DEFAULT_POSITION)).toBe(false);
    expect(isMoveLegal({ from: 'e2', to: 'e5' }, DEFAULT_POSITION)).toBe(false);
  });

  test('a promotion needs its piece', () => {
    expect(isMoveLegal({ from: 'e7', to: 'e8', promotion: 'q' }, PROMOTION)).toBe(true);
    expect(isMoveLegal({ from: 'e7', to: 'e8' }, PROMOTION)).toBe(false);
    expect(isPromotion('e7', 'e8', PROMOTION)).toBe(true);
    expect(isPromotion('a1', 'a2', PROMOTION)).toBe(false);
  });

  test('play only legal moves', () => {
    expect(getLegalMove('e4', DEFAULT_POSITION)?.after).toBe(
      'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1',
    );
    expect(getLegalMove('Ke2', DEFAULT_POSITION)).toBeNull();
  });

  test('compare moves by the positions before and after them', () => {
    const a = getLegalMove('e4', DEFAULT_POSITION);
    const b = getLegalMove('e2e4', DEFAULT_POSITION);
    expect(areMovesEqual(a, b)).toBe(true);
    expect(areMovesEqual(a, getLegalMove('d4', DEFAULT_POSITION))).toBe(false);
    expect(areMovesEqual(a, null)).toBe(false);
  });

  test("list each piece's destinations for the board", () => {
    const dests = toDests(DEFAULT_POSITION);
    expect(dests.size).toBe(10); // 8 pawns and 2 knights
    expect(dests.get('g1')?.sort()).toEqual(['f3', 'h3']);
    expect(dests.get('e2')?.sort()).toEqual(['e3', 'e4']);
    expect(dests.has('e1')).toBe(false);
  });
});
