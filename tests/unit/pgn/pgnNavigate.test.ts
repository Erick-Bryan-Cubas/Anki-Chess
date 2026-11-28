import { describe, expect, test } from 'vitest';
import { navigateNextMove, navigatePrevMove } from '$features/pgn/pgnNavigate';

describe('navigateNextMove', () => {
  test('starts the game at its first move', () => {
    expect(navigateNextMove([])).toEqual([0]);
  });

  test('goes on along the same line, inside a variation too', () => {
    expect(navigateNextMove([3])).toEqual([4]);
    expect(navigateNextMove([4, 'v', 0, 2])).toEqual([4, 'v', 0, 3]);
  });
});

describe('navigatePrevMove', () => {
  test('stays at the start', () => {
    expect(navigatePrevMove([])).toEqual([]);
  });

  test('goes back along the line, to the start from its first move', () => {
    expect(navigatePrevMove([4])).toEqual([3]);
    expect(navigatePrevMove([0])).toEqual([]);
    expect(navigatePrevMove([4, 'v', 0, 2])).toEqual([4, 'v', 0, 1]);
  });

  test("from a variation's first move, to the move before the one it replaces", () => {
    expect(navigatePrevMove([4, 'v', 0, 0])).toEqual([3]);
    expect(navigatePrevMove([4, 'v', 0, 2, 'v', 1, 0])).toEqual([4, 'v', 0, 1]);
    // A variation of the first move: back to the start
    expect(navigatePrevMove([0, 'v', 0, 0])).toEqual([]);
  });

  test('undoes navigateNextMove', () => {
    for (const path of [[2], [4, 'v', 0, 1], [4, 'v', 0, 2, 'v', 1, 3]] as const) {
      expect(navigatePrevMove(navigateNextMove([...path]))).toEqual(path);
    }
  });
});
