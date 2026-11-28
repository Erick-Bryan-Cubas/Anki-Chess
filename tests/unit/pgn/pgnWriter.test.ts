import { describe, expect, test } from 'vitest';
import { Chess, DEFAULT_POSITION } from 'chess.js';
import type { CustomPgnGame } from '$Types/ChessStructs';
import { parsePGN } from '$features/pgn/pgnParsing';
import { augmentPgnTree } from '$features/pgn/augmentPgn';
import { writePgn, writePgnFrom } from '$features/pgn/pgnWriter';
import { startFen, studyPgn } from '../../fixtures/pgnExport';

function load(pgn: string): CustomPgnGame {
  const { parsedPgn } = parsePGN(pgn);
  augmentPgnTree(parsedPgn.moves, [], new Chess(parsedPgn.tags?.FEN ?? DEFAULT_POSITION), new Map());
  return parsedPgn;
}

describe('writePgn', () => {
  test('writes the tags, comments, commands, NAGs and variations back', () => {
    const pgn = writePgn(load(studyPgn));
    expect(pgn).toContain('[Date "1966.??.??"]');
    expect(pgn).toContain('[WhiteElo "2620"]');
    expect(pgn).toContain(
      '{ Intro } 1... e5 $1 { [%cal Gg8f6] [%eval 0.2] Solid } (1... c5 { Sicilian } 2. Nf3 (2. Nc3 Nc6) 2... d6) 2. Nf3 Nc6 3. Bb5 0-1',
    );
    // The Seven Tag Roster first
    expect(pgn.indexOf('[Result')).toBeLessThan(pgn.indexOf('[WhiteElo'));
  });

  test("gets its own id instead of the card's, so a card made from it is another card", () => {
    const pgn = writePgn(load(studyPgn));
    expect(pgn).toMatch(/\[AnkiChessId "analysis\/[0-9a-f]{8}"\]/);
    expect(pgn).not.toContain('[AnkiChessId "study/abcdefgh/ijklmnop"]');
    expect(pgn.match(/\[AnkiChessId/g)).toHaveLength(1);
    expect(pgn).toContain('[ChapterURL "https://lichess.org/study/abcdefgh/ijklmnop"]');
    expect(pgn).toContain(`[FEN "${startFen}"]`);
  });

  test('reads back to the same game', () => {
    const once = writePgn(load(studyPgn));
    expect(writePgn(load(once))).toBe(once);
  });

  test('writes the moves added while analysing', () => {
    const game = load(studyPgn);
    const chess = new Chess(startFen);
    const move = chess.move('d5');
    game.moves[0].variations.push([
      {
        ...game.moves[0],
        san: move.san,
        before: move.before,
        after: move.after,
        turn: 'b',
        nag: [],
        commentAfter: undefined,
        commentDiag: undefined,
        variations: [],
      },
    ]);
    expect(writePgn(game)).toContain('2... d6) (1... d5) 2. Nf3');
  });
});

describe('writePgnFrom', () => {
  test('starts a new game from a position inside a variation', () => {
    const game = load(studyPgn);
    // After 1... c5, the first move of the first variation of 1... e5
    const pgn = writePgnFrom(game, [0, 'v', 0, 0], startFen);
    const fen = game.moves[0].variations[0][0].after;

    expect(pgn).toContain(`[FEN "${fen}"]`);
    expect(pgn).toContain('[SetUp "1"]');
    expect(pgn).toContain('[White "Spassky, Boris V"]');
    expect(pgn).toMatch(/\n\n2\. Nf3 \(2\. Nc3 Nc6\) 2\.\.\. d6 0-1$/);
    // Its own id, so the importer never takes it for the chapter
    expect(pgn).toMatch(/\[AnkiChessId "analysis\/[0-9a-f]{8}"\]/);
    expect(pgn.match(/\[AnkiChessId/g)).toHaveLength(1); // the chapter's id is gone
    // And it is a game the template can load
    expect(load(pgn).moves.map((m) => m.san)).toEqual(['Nf3', 'd6']);
  });

  test('from the start of the game, and from a position with no moves after it', () => {
    const game = load(studyPgn);
    expect(writePgnFrom(game, [], startFen)).toContain(`[FEN "${startFen}"]`);
    expect(writePgnFrom(game, [], startFen)).toContain('1... e5 $1');

    const end = writePgnFrom(game, [3], startFen); // after 3. Bb5
    expect(end).toContain(`[FEN "${game.moves[3].after}"]`);
    expect(end).toMatch(/\n\n0-1$/);
  });

  test('the same analysis keeps the same id', () => {
    const a = writePgnFrom(load(studyPgn), [0], startFen);
    const b = writePgnFrom(load(studyPgn), [0], startFen);
    const c = writePgnFrom(load(studyPgn), [1], startFen);
    const id = (pgn: string) => pgn.match(/\[AnkiChessId "([^"]+)"\]/)![1];
    expect(id(a)).toBe(id(b));
    expect(id(a)).not.toBe(id(c));
  });
});
