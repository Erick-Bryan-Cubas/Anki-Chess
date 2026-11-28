// Serves the stand-in reviewer (this folder) and the card's media as the add-on installs
// them (dist-anki/collection.media, from npm run build:anki-media), on one origin.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const PORT = Number(process.env.PERF_PORT ?? 5199);
const HARNESS = path.resolve(import.meta.dirname);
const MEDIA = path.resolve(import.meta.dirname, '../../../dist-anki/collection.media');

const TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.mp3': 'audio/mpeg',
  '.woff2': 'font/woff2',
  '.wasm': 'application/wasm',
};

if (!fs.existsSync(MEDIA)) {
  console.error(`Missing ${MEDIA}: run npm run build:anki-media first.`);
  process.exit(1);
}

http
  .createServer((req, res) => {
    const name =
      decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname).replace(/^\/+/, '') ||
      'reviewer.html';
    const file = [HARNESS, MEDIA]
      .map((dir) => path.join(dir, name))
      .find((f) => fs.existsSync(f) && fs.statSync(f).isFile());
    if (!file || (!file.startsWith(HARNESS) && !file.startsWith(MEDIA))) {
      res.writeHead(404).end();
      return;
    }
    const modified = fs.statSync(file).mtime.toUTCString();
    if (req.headers['if-modified-since'] === modified) {
      res.writeHead(304).end();
      return;
    }
    res.writeHead(200, {
      'Content-Type': TYPES[path.extname(file)] ?? 'application/octet-stream',
      'Last-Modified': modified,
    });
    fs.createReadStream(file).pipe(res);
  })
  .listen(PORT, () => console.log(`perf reviewer on http://localhost:${PORT}`));
