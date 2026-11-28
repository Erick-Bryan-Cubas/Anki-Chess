// A stand-in for Anki desktop's reviewer (ts/reviewer in Anki's code): one page for the
// whole review session, where each side of a card replaces #qa and its scripts run again,
// in order, the next one after the script before has loaded. The card's bundle therefore
// runs once per side, as it does on Anki desktop since 2.1.41.
(() => {
  const longTasks = [];
  try {
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries())
        longTasks.push({ start: entry.startTime, duration: entry.duration });
    }).observe({ type: 'longtask', buffered: true });
  } catch {
    // No long task timing in this browser
  }

  function replaceScript(old) {
    return new Promise((resolve) => {
      const script = document.createElement('script');
      for (const attribute of old.attributes) script.setAttribute(attribute.name, attribute.value);
      script.appendChild(document.createTextNode(old.innerHTML));
      if (old.src) {
        const start = performance.now();
        script.addEventListener('load', () => resolve(performance.now() - start));
        script.addEventListener('error', () => resolve(performance.now() - start));
        old.replaceWith(script);
      } else {
        old.replaceWith(script);
        resolve(0);
      }
    });
  }

  function markTime(name, since) {
    const entries = performance
      .getEntriesByName(`ankichess:${name}`, 'mark')
      .filter((e) => e.startTime >= since);
    return entries.length ? entries[entries.length - 1].startTime : null;
  }

  function waitForMark(name, since, timeout = 30000) {
    return new Promise((resolve) => {
      const found = markTime(name, since);
      if (found !== null) return resolve(found);
      const started = performance.now();
      const check = () => {
        const time = markTime(name, since);
        if (time !== null) return resolve(time);
        if (performance.now() - started > timeout) return resolve(null);
        setTimeout(check, 5);
      };
      check();
    });
  }

  // The main thread is free: a frame was painted and the idle callback ran
  function idle() {
    return new Promise((resolve) =>
      requestAnimationFrame(() => {
        const done = () => resolve(performance.now());
        if ('requestIdleCallback' in window) requestIdleCallback(done, { timeout: 2000 });
        else setTimeout(done, 0);
      }),
    );
  }

  const blocking = (since, until) =>
    longTasks
      .filter((t) => t.start >= since && t.start <= until)
      .reduce((sum, t) => sum + Math.max(0, t.duration - 50), 0);

  window.ankiHarness = {
    /** Show a side of a card as Anki does; resolves once its board is ready and the page idle. */
    async show(html) {
      const start = performance.now();
      const qa = document.getElementById('qa');
      for (const video of qa.getElementsByTagName('video')) video.pause();
      qa.innerHTML = html;
      let scriptMs = 0;
      for (const old of [...qa.getElementsByTagName('script')])
        scriptMs += await replaceScript(old);
      const board = await waitForMark('board-ready', start);
      const end = await idle();
      const mountStart = markTime('mount-start', start);
      const mountEnd = markTime('mount-end', start);
      return {
        scriptMs,
        mountMs: mountStart !== null && mountEnd !== null ? mountEnd - mountStart : null,
        boardReadyMs: board === null ? null : board - start,
        idleMs: end - start,
        blockingMs: blocking(start, end),
      };
    },

    /** A key press handled by the card(s), until the next frame is painted. */
    async press(key) {
      const start = performance.now();
      window.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
      const handlers = performance.now() - start;
      await new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve, 0)));
      return { handlersMs: handlers, frameMs: performance.now() - start };
    },

    waitForMark,
    markTime,
    idle,
  };
})();
