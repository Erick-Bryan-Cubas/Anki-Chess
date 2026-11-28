import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, test } from 'vitest';
import { Chess, DEFAULT_POSITION } from 'chess.js';
import type { CustomPgnMove } from '$Types/ChessStructs';
import { parsePGN } from '$features/pgn/pgnParsing';
import { augmentPgnTree, indexPgnTree } from '$features/pgn/augmentPgn';

const fixture = (name: string) => fs.readFileSync(path.join('addon/tests/fixtures', name), 'utf-8');
const PGNS = {
  puzzle: fixture('pl05a.pgn').split(/\n\n\n(?=\[Event)/)[0],
  chesscom: fixture('chesscom_review.pgn'),
  analysed: fixture('lichess_analysed.pgn'),
};

function augmented(pgn: string) {
  const { parsedPgn } = parsePGN(pgn);
  const map = new Map<string, CustomPgnMove>();
  const startFen = parsedPgn.tags?.FEN ?? DEFAULT_POSITION;
  augmentPgnTree(parsedPgn.moves, [], new Chess(startFen), map);
  return { game: parsedPgn, map, startFen };
}

// What each move of the tree gets: its place, position, flags and the game up to it
const FIELDS = [
  'pgnPath',
  'before',
  'after',
  'from',
  'to',
  'flags',
  'san',
  'promotion',
  'history',
  'isCheck',
  'isCheckmate',
  'isStalemate',
  'isThreefoldRepetition',
  'isDraw',
] as const;
const digest = (map: Map<string, CustomPgnMove>) =>
  createHash('sha1')
    .update(
      JSON.stringify(
        [...map].map(([key, move]) => [key, FIELDS.map((f) => move[f as keyof CustomPgnMove])]),
      ),
    )
    .digest('hex');

describe('augmentPgnTree', () => {
  // The fingerprint of every field of every move: an optimisation must not change any.
  // It reads the history of every move, which the card only does for one move at a time:
  // seconds for the analysed game.
  for (const [name, pgn] of Object.entries(PGNS)) {
    test(`augments every move of the ${name} PGN as before`, { timeout: 60_000 }, () => {
      const { map } = augmented(pgn);
      expect(map.size).toBeGreaterThan(0);
      expect(digest(map)).toMatchSnapshot();
    });
  }

  test('maps each move by its path, variations included', () => {
    const { game, map } = augmented(PGNS.analysed);
    expect(map.get('0')).toBe(game.moves[0]);
    const withVariation = game.moves.findIndex((m) => m.variations?.length);
    const first = game.moves[withVariation].variations[0][0];
    expect(map.get(`${withVariation},v,0,0`)).toBe(first);
    expect(first.pgnPath).toEqual([withVariation, 'v', 0, 0]);
  });

  test("a move's history is the game up to it, which chess.js loads back", () => {
    const { game, map, startFen } = augmented(PGNS.chesscom);
    const withVariation = game.moves.findIndex((m) => m.variations?.length);
    const variationMove = game.moves[withVariation].variations[0][0];
    // The variation replaces the move it branches from: the game is the moves before it
    const chess = new Chess(startFen);
    for (const m of game.moves.slice(0, withVariation)) chess.move(m.san);
    chess.move(variationMove.san);
    expect(variationMove.history).toBe(chess.pgn());

    const loaded = new Chess();
    loaded.loadPgn(variationMove.history);
    expect(loaded.fen()).toBe(variationMove.after);
    expect(map.get(variationMove.pgnPath.join(','))!.history).toBe(variationMove.history);
  });

  test('history keeps the FEN the game starts from, as chess.pgn() writes it', () => {
    // chess.js leaves the en passant square out of fen() when no pawn can take: the
    // history must still be the game as it was loaded, as before it was written lazily
    const fen = 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1';
    const { parsedPgn } = parsePGN(`[FEN "${fen}"]\n[SetUp "1"]\n\n1... e5 2. Nf3 *`);
    const chess = new Chess(fen);
    augmentPgnTree(parsedPgn.moves, [], chess, new Map());
    const eager = new Chess(fen);
    eager.move('e5');
    eager.move('Nf3');
    expect(parsedPgn.moves[1].history).toBe(eager.pgn());
    expect(parsedPgn.moves[1].history).toContain(`[FEN "${fen}"]`);
  });

  test('marks check, checkmate and the end of the game', () => {
    const { map } = augmented('1. f3 e5 2. g4 Qh4# 0-1');
    const mate = map.get('3')!;
    expect(mate.isCheck).toBe(true);
    expect(mate.isCheckmate).toBe(true);
    expect(mate.isStalemate).toBe(false);
    expect(mate.isDraw).toBe(false);
    expect(map.get('2')!.isCheck).toBe(false);

    // Black's king on h8 has no move after Qg6, and isn't in check
    const stalemate = augmented(
      '[FEN "7k/5K2/8/6Q1/8/8/8/8 w - - 0 1"]\n[SetUp "1"]\n\n1. Qg6 *',
    ).map.get('0')!;
    expect(stalemate.isStalemate).toBe(true);
    expect(stalemate.isDraw).toBe(true);
    expect(stalemate.isCheckmate).toBe(false);
  });

  test('indexPgnTree maps the same moves as augmentPgnTree, in the same order', () => {
    const { game, map } = augmented(PGNS.analysed);
    const index = new Map<string, CustomPgnMove>();
    indexPgnTree(game.moves, index);
    expect([...index.keys()]).toEqual([...map.keys()]);
    for (const [key, move] of index) expect(move).toBe(map.get(key));
  });

  test('history is written once, when read, and can still be set', () => {
    const { game } = augmented(PGNS.puzzle);
    const move = game.moves[1];
    const descriptor = Object.getOwnPropertyDescriptor(move, 'history')!;
    expect(descriptor.get).toBeTypeOf('function');
    expect(descriptor.enumerable).toBe(true);
    expect(move.history).toBe(move.history);
    expect(move.history).toContain(game.moves[0].san);
    move.history = 'set by hand';
    expect(move.history).toBe('set by hand');
  });

  test('rejects an illegal move with its notation', () => {
    expect(() => augmented('1. e4 e5 2. Ke3 *')).toThrow(/Move legality error on "Ke3"/);
  });
});
