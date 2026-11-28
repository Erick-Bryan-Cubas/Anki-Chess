import { describe, expect, test } from 'vitest';
import { materialDiff } from '$features/chessJs/material';
import { playerInfo } from '$features/pgn/players';
import { mirrorPGN, parsePGN } from '$features/pgn/pgnParsing';
import { puzzleFen, puzzlePgn } from '../../fixtures/playerBars';

describe('materialDiff', () => {
  test('counts the pieces on the board of a position set up from a FEN', () => {
    expect(materialDiff(puzzleFen)).toEqual({
      w: { pieces: ['p', 'p', 'p'], score: 3 },
      b: { pieces: [], score: 0 },
    });
  });

  test('lists the surplus of each side and the points of the side ahead', () => {
    // White: rook and pawn (6); black: knight and two pawns (5)
    expect(materialDiff('4k3/pp6/2n5/8/8/8/P7/R3K3 w - - 0 1')).toEqual({
      w: { pieces: ['r'], score: 1 },
      b: { pieces: ['n', 'p'], score: 0 },
    });
    // White: bishop; black: knight
    expect(materialDiff('4k3/8/2n5/8/8/8/8/2B1K3 w - - 0 1')).toEqual({
      w: { pieces: ['b'], score: 0 },
      b: { pieces: ['n'], score: 0 },
    });
    // White: queen; black: two rooks
    expect(materialDiff('r3k2r/8/8/8/8/8/8/3QK3 w - - 0 1')).toEqual({
      w: { pieces: ['q'], score: 0 },
      b: { pieces: ['r', 'r'], score: 1 },
    });
  });

  test('is level at the start', () => {
    expect(materialDiff('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1')).toEqual({
      w: { pieces: [], score: 0 },
      b: { pieces: [], score: 0 },
    });
  });
});

describe('playerInfo', () => {
  test('reads the name, title, rating and result of each side', () => {
    const tags = { White: 'Bannik, Anatoly', WhiteElo: 2450, Black: 'Petrosian, Tigran V', BlackTitle: 'GM', Result: '0-1' };
    expect(playerInfo(tags, 'w')).toEqual({ name: 'Bannik, Anatoly', title: '', elo: '2450', result: '0' });
    expect(playerInfo(tags, 'b')).toEqual({ name: 'Petrosian, Tigran V', title: 'GM', elo: '', result: '1' });
    expect(playerInfo({ Result: '1/2-1/2' }, 'b').result).toBe('½');
  });

  test('writes NN for a missing or unknown name, and drops unknown values', () => {
    expect(playerInfo(undefined, 'w')).toEqual({ name: 'NN', title: '', elo: '', result: '' });
    expect(playerInfo({ White: '?', WhiteElo: '?', WhiteTitle: '-', Result: '*' }, 'w')).toEqual({
      name: 'NN',
      title: '',
      elo: '',
      result: '',
    });
    expect(playerInfo({ Black: '  ', BlackElo: 0 }, 'b')).toEqual({ name: 'NN', title: '', elo: '', result: '' });
  });

  test('swaps the players when a mirrored puzzle inverts the colours', () => {
    const { parsedPgn } = parsePGN(puzzlePgn);
    mirrorPGN(parsedPgn, 'invert');
    const tags = parsedPgn.tags as Record<string, unknown>;
    expect(playerInfo(tags, 'w')).toEqual({ name: 'Petrosian, Tigran V', title: 'GM', elo: '2600', result: '1' });
    expect(playerInfo(tags, 'b')).toEqual({ name: 'NN', title: '', elo: '', result: '0' });
  });
});
