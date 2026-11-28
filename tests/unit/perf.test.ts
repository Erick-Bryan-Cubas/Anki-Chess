import { afterEach, describe, expect, test } from 'vitest';
import { perfMark, perfMarkOnce, perfReset } from '$utils/perf';

const marks = () =>
  performance
    .getEntriesByType('mark')
    .map((m) => m.name)
    .filter((n) => n.startsWith('ankichess:'));

describe('performance marks', () => {
  afterEach(() => performance.clearMarks());

  test('are named for the card, in the order they happen', () => {
    perfMark('mount-start');
    perfMark('mount-end');
    expect(marks()).toEqual(['ankichess:mount-start', 'ankichess:mount-end']);
  });

  test('once per card: the first board, the first analysis line', () => {
    perfMarkOnce('board-ready');
    perfMarkOnce('board-ready');
    expect(marks()).toEqual(['ankichess:board-ready']);
  });

  test("a new card clears the card's marks before, and leaves the others", () => {
    performance.mark('someone-else');
    perfMark('mount-start');
    perfMarkOnce('engine-first-line');
    perfReset();
    expect(marks()).toEqual([]);
    expect(performance.getEntriesByName('someone-else')).toHaveLength(1);
    perfMarkOnce('engine-first-line');
    expect(marks()).toEqual(['ankichess:engine-first-line']);
  });

  test('never throw where the API is missing', () => {
    const original = globalThis.performance;
    Object.defineProperty(globalThis, 'performance', { value: undefined, configurable: true });
    try {
      expect(() => {
        perfMark('mount-start');
        perfMarkOnce('board-ready');
        perfReset();
      }).not.toThrow();
    } finally {
      Object.defineProperty(globalThis, 'performance', { value: original, configurable: true });
    }
  });
});
