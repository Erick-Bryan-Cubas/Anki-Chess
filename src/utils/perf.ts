/**
 * Marks of the card's start-up (User Timing API): the performance tests (tests/perf) read
 * them, and they show in the Performance panel of DevTools, also on Anki desktop with
 * QTWEBENGINE_REMOTE_DEBUGGING=8080. A mark costs microseconds; the ones of the card
 * before are cleared when a card mounts, so a review session doesn't accumulate them.
 */
export type PerfMark =
  | 'mount-start'
  | 'mount-end'
  | 'board-ready'
  | 'engine-boot'
  | 'engine-ready'
  | 'engine-first-line';

const PREFIX = 'ankichess:';

export function perfMark(name: PerfMark): void {
  try {
    performance.mark(PREFIX + name);
  } catch {
    // Old webviews without the User Timing API
  }
}

/** Marks once per card: the first board, the first analysis line. */
export function perfMarkOnce(name: PerfMark): void {
  try {
    if (!performance.getEntriesByName(PREFIX + name, 'mark').length) perfMark(name);
  } catch {
    // As above
  }
}

/** A new card: the marks of the card before go. */
export function perfReset(): void {
  try {
    for (const entry of performance.getEntriesByType('mark')) {
      if (entry.name.startsWith(PREFIX)) performance.clearMarks(entry.name);
    }
  } catch {
    // As above
  }
}
