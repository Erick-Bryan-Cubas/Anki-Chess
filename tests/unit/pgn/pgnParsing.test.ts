import { describe, expect, test } from 'vitest';
import { DEFAULT_POSITION } from 'chess.js';
import { cleanComment, hasPgnComments, isFen, mirrorPGN, parsePGN } from '$features/pgn/pgnParsing';
import { checkCastleRights, mirrorFen } from '$features/pgn/mirror';

describe('isFen', () => {
  test('tells a position from a game', () => {
    expect(isFen(DEFAULT_POSITION)).toBe(true);
    expect(isFen('  8/8/8/8/8/k7/8/K6R b - - 0 1')).toBe(true);
    expect(isFen('1. e4 e5 *')).toBe(false);
    expect(isFen('[FEN "8/8/8/8/8/k7/8/K6R b - - 0 1"]\n\n1... Kb3 *')).toBe(false);
    expect(isFen(undefined)).toBe(false);
    expect(isFen(null)).toBe(false);
  });
});

describe('comments', () => {
  test('leave out the commands, keep the text', () => {
    expect(cleanComment('[%cal Gb7b5] [%eval 0.2] A solid move')).toBe('A solid move');
    expect(cleanComment('[%csl Rd5]')).toBe('');
    expect(cleanComment(undefined)).toBe('');
  });

  test('count only when they have text to show', () => {
    expect(hasPgnComments('1. e4 { The best by test } e5 *')).toBe(true);
    expect(hasPgnComments('1. e4 { [%eval 0.3] } e5 { [%clk 0:05:00] } *')).toBe(false);
    expect(hasPgnComments('1. e4 e5 *')).toBe(false);
    expect(hasPgnComments(null)).toBe(false);
  });
});

describe('parsePGN', () => {
  test('reads the tags, moves, variations and comments', () => {
    const { parsedPgn, error } = parsePGN(
      '[White "Morphy"]\n\n1. e4 { King pawn } e5 (1... c5) 2. Nf3 *',
    );
    expect(error).toBeUndefined();
    expect(parsedPgn.tags?.White).toBe('Morphy');
    expect(parsedPgn.moves.map((m) => m.notation.notation)).toEqual(['e4', 'e5', 'Nf3']);
    expect(parsedPgn.moves[1].variations[0][0].notation.notation).toBe('c5');
    expect(parsedPgn.moves[0].commentAfter).toBe(' King pawn ');
  });

  test('wraps a FEN in a game to play from it', () => {
    const fen = '8/8/8/8/8/k7/8/K6R b - - 0 1';
    const { parsedPgn, error } = parsePGN(fen);
    expect(error).toBeUndefined();
    expect(parsedPgn.tags?.FEN).toBe(fen);
    expect(parsedPgn.moves).toEqual([]);
  });

  test('falls back to the start position and says why for a PGN it cannot read', () => {
    const { parsedPgn, error } = parsePGN('1. e4 {unclosed comment');
    expect(error).toBeTruthy();
    expect(parsedPgn.tags?.FEN).toBe(DEFAULT_POSITION);
  });
});

describe('mirroring', () => {
  const fen = 'r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 0 1';

  test('leaves the original as it is', () => {
    expect(mirrorFen(fen, 'original')).toBe(fen);
  });

  test('inverts the colours: the board turned half a turn, the other side to move', () => {
    const inverted = mirrorFen('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1', 'invert');
    // e2 becomes d7 (rank and file turned), the white pawn a black one
    expect(inverted.split(' ')[0]).toBe('3k4/3p4/8/8/8/8/8/3K4');
    expect(inverted.split(' ')[1]).toBe('b');
  });

  test('only plays a mirror without castling rights', () => {
    expect(checkCastleRights(fen)).toBe(true);
    expect(checkCastleRights('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1')).toBe(false);
    expect(checkCastleRights('bad fen')).toBe(false);
  });

  test("the game's moves follow the mirrored board", () => {
    const { parsedPgn } = parsePGN(
      '[FEN "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"]\n[SetUp "1"]\n\n1. e4 Kd7 *',
    );
    mirrorPGN(parsedPgn, 'invert');
    expect(parsedPgn.tags?.FEN?.split(' ')[1]).toBe('b');
    expect(parsedPgn.moves.map((m) => m.notation.notation)).toEqual(['d5', 'Ke2']);
  });
});
