export type SaveResult = { error?: string };

export async function forkCommand<T>(command: string, payload: unknown): Promise<T | null> {
  // The template manager can render before Anki's WebChannel installs pycmd.
  for (let attempt = 0; typeof pycmd !== 'function' && attempt < 40; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  if (typeof pycmd !== 'function') return null;
  const message = `ankiChessFork:${command}:${JSON.stringify(payload)}`;
  return new Promise((resolve) => {
    try {
      pycmd(message, (response) => resolve((response as T) ?? null));
    } catch {
      resolve(null);
    }
  });
}
