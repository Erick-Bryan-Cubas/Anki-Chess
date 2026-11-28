import { expect, test } from 'vitest';
import { normalizeCastling } from '$features/pgn/pgnParsing';
import {  } from '../../fixtures/zeroCastling';

test('normalizes zero castling without touching results', () => {
  expect(normalizeCastling('4. 0-0 Nf6 5. d3 0-0 1-0')).toBe('4. O-O Nf6 5. d3 O-O 1-0');
  expect(normalizeCastling('8. 0-0-0 0-0-0 9. Kb1 0-1')).toBe('8. O-O-O O-O-O 9. Kb1 0-1');
  expect(normalizeCastling('4.0-0 Nf6 5...0-0+ (5... 0-0-0#) *')).toBe(
    '4.O-O Nf6 5...O-O+ (5... O-O-O#) *',
  );
  expect(normalizeCastling('12. 0-0!? 0-0?! 1/2-1/2')).toBe('12. O-O!? O-O?! 1/2-1/2');
  expect(normalizeCastling('[Result "1-0"]\n\n1. e4 { won 10-0 } *')).toBe(
    '[Result "1-0"]\n\n1. e4 { won 10-0 } *',
  );
});
