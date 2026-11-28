import { describe, expect, test } from 'vitest';
import {
  checkAttempt,
  counts,
  isStructurePgn,
  parseBoard,
  parseStructure,
} from '$features/structure/structure';
import { STRUCTURE } from '../../fixtures/structure';

describe('structure logic', () => {
  test('recognises structure cards', () => {
    expect(isStructurePgn(STRUCTURE)).toBe(true);
    // Pasted by hand: a FEN without kings and no moves
    expect(isStructurePgn('[FEN "8/pp6/8/8/8/8/PP6/8 w - - 0 1"]\n\n{ plans } *')).toBe(true);
    // The board can play it: an exercise without moves stays a normal card
    expect(isStructurePgn('[FEN "4k3/8/8/8/8/8/8/4K3 w - - 0 1"]\n\n*')).toBe(false);
    expect(isStructurePgn('[FEN "8/pp6/8/8/8/8/PP6/8 w - - 0 1"]\n\n1. b4 *')).toBe(false);
    expect(isStructurePgn('1. e4 e5 *')).toBe(false);
  });

  test('reads the target, side, plans and marks', () => {
    const s = parseStructure(STRUCTURE);
    expect(s.side).toBe('black');
    expect(s.target.size).toBe(14);
    expect(counts(s.target, 'black').pawn).toBe(7);
    expect(s.shapes).toEqual([
      { orig: 'd5', brush: 'green' },
      { orig: 'f6', dest: 'd5', brush: 'green' },
    ]);
    expect(s.comment).toContain('Plano das brancas:\n1. Colocar um cavalo em d5.');
    expect(s.comment).not.toContain('%c');
    expect(s.id).toBe('study/w7B3QmIi/3CY8U1bO');
  });

  test('checks only your side', () => {
    const s = parseStructure(STRUCTURE);
    const board = parseBoard('8/1p3ppp/p7/2p5/4P3/8/PPP2PPP/8');
    // b7 f7 g7 h7 a6 right, c5 wrong; d6 and e5 missing; the white pawns aren't judged
    const result = checkAttempt(s.target, board, 'black');
    expect(result.correct.sort()).toEqual(['a6', 'b7', 'f7', 'g7', 'h7']);
    expect(result.wrong).toEqual(['c5']);
    expect(result.missing.sort()).toEqual(['d6', 'e5']);
    // A knight where a pawn goes is wrong, and the pawn is still missing
    const knight = new Map(board).set('d6', { role: 'knight', color: 'black' });
    expect(checkAttempt(s.target, knight, 'black').wrong).toContain('d6');
    expect(checkAttempt(s.target, knight, 'black').missing).toContain('d6');
  });
});
