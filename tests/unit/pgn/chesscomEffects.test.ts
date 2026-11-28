import { expect, test } from 'vitest';
import { mirrorPGN, parsePGN } from '$features/pgn/pgnParsing';
import { parseEffects } from '$features/pgn/chesscomEffects';
import { reviewPgn } from '../../fixtures/chesscomReview';

test('reads Chess.com marks', () => {
  const [mistake] = parseEffects('a4;square;a4;type;Mistake;size;100%25;animated;false;persistent;true');
  expect(mistake.square).toBe('a4');
  expect(mistake.badge.tint).toBe(true);

  const gameEnd = parseEffects(
    'g1;square;g1;type;Winner;animated;true,g8;square;g8;type;CheckmateBlack;animated;true,e4;square;e4;type;Unknown',
  );
  expect(gameEnd.map((e) => [e.square, e.badge.tint])).toEqual([
    ['g1', false],
    ['g8', false],
  ]);
});

test('parses the export and mirrors its marks', () => {
  const { parsedPgn, error } = parsePGN(reviewPgn);
  expect(error).toBeUndefined();
  expect(parsedPgn.moves[1].commentDiag?.c_effect).toMatch(/^a4;square;a4;type;Mistake;/);
  mirrorPGN(parsedPgn, 'invert');
  expect(parsedPgn.moves[1].commentDiag?.c_effect).toMatch(/^h5;square;h5;type;Mistake;/);
});
