// Micro-benchmarks of what the card does with its PGN before the board shows: npm run test:bench.
// Fixtures: a gamebook exercise, a Chess.com review, a Lichess game analysed by the computer.
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'vitest';
import { Chess, DEFAULT_POSITION } from 'chess.js';
import { parsePGN, mirrorPGN } from '$features/pgn/pgnParsing';
import { augmentPgnTree } from '$features/pgn/augmentPgn';
import type { CustomPgnMove } from '$Types/ChessStructs';

const fixture = (name: string) => fs.readFileSync(path.join('addon/tests/fixtures', name), 'utf-8');
const PGNS = {
  puzzle: fixture('pl05a.pgn').split(/\n\n\n(?=\[Event)/)[0],
  chesscom: fixture('chesscom_review.pgn'),
  analysed: fixture('lichess_analysed.pgn'),
};

function mountPgn(pgn: string) {
  const { parsedPgn } = parsePGN(pgn);
  mirrorPGN(parsedPgn, 'original');
  const map = new Map<string, CustomPgnMove>();
  augmentPgnTree(parsedPgn.moves, [], new Chess(parsedPgn.tags?.FEN ?? DEFAULT_POSITION), map);
}

for (const [name, pgn] of Object.entries(PGNS)) {
  test(`${name}: reading the PGN, and all a card does with it on mount`, async ({ bench }) => {
    await bench.compare(
      bench(`${name}: parsePGN`, { writeResult: `reports/bench/${name}-parse.json` }, () => {
        parsePGN(pgn);
      }),
      bench(
        `${name}: parse + mirror + augmentPgnTree`,
        { writeResult: `reports/bench/${name}-mount.json` },
        () => mountPgn(pgn),
      ),
    );
  });
}
