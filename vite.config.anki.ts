import { defineConfig } from 'vite';
import { sharedViteConfig } from './shared-vite-config';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { resolve } from 'path';
import Icons from 'unplugin-icons/vite';
import { visualizer } from 'rollup-plugin-visualizer';
import fs from 'fs';

const pkg = JSON.parse(fs.readFileSync('./package.json', 'utf-8'));
const versionedName = `_ankiChessFork${pkg.version}`;

// A simple plugin to delete files not required for anki
const cleanupDistPlugin = () => {
  return {
    name: 'cleanup-dist',
    closeBundle: () => {
      const distPath = resolve(__dirname, 'dist-anki/collection.media');
      const filesToDelete = ['index.html', 'favicon.ico'];

      filesToDelete.forEach((file) => {
        const filePath = resolve(distPath, file);
        if (fs.existsSync(filePath)) {
          fs.unlinkSync(filePath);
          console.log(`Deleted ${file}`);
        }
      });
    },
  };
};

// Anki desktop keeps its reviewer webview across cards and re-runs <script src="./_ankiChessFork*.js">
// on every side. Guard the IIFE so the 1.47 MB bundle + CSS inject once per session and subsequent
// card sides immediately call window.mountChess() with zero re-evaluation or duplicate <style> tags.
const singletonBundlePlugin = () => {
  const versionLiteral = JSON.stringify(pkg.version);
  return {
    name: 'singleton-anki-bundle',
    enforce: 'post' as const,
    generateBundle(
      _options: unknown,
      bundle: Record<string, { type: string; fileName: string; code?: string }>,
    ) {
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== 'chunk' || typeof chunk.code !== 'string') continue;
        if (!chunk.fileName.startsWith('_ankiChessFork')) continue;
        let out = chunk.code;
        const styleNeedle = 'document.createElement("style")';
        if (!out.includes(styleNeedle)) {
          throw new Error(
            `singleton-anki-bundle: expected ${styleNeedle} in ${chunk.fileName}`,
          );
        }
        out = out.replace(
          styleNeedle,
          '(document.getElementById("ankichess-style")||Object.assign(document.createElement("style"),{id:"ankichess-style"}))',
        );
        const guard =
          `if(window.__ankiChessBundle===${versionLiteral}&&document.getElementById("ankichess-style")&&typeof window.mountChess==="function"){if(document.getElementById("chessRs-root"))window.mountChess();return;}window.__ankiChessBundle=${versionLiteral};`;
        const strictNeedle = '"use strict";';
        const idx = out.indexOf(strictNeedle);
        if (idx === -1) {
          throw new Error(
            `singleton-anki-bundle: expected ${strictNeedle} in ${chunk.fileName}`,
          );
        }
        out =
          out.slice(0, idx + strictNeedle.length) +
          guard +
          out.slice(idx + strictNeedle.length);
        chunk.code = out;
      }
    },
  };
};

export default defineConfig(sharedViteConfig({
  plugins: [
    svelte(),
    cleanupDistPlugin(),
    Icons({
      compiler: 'svelte',
      autoInstall: true,
    }),
    // ANALYZE=1: a treemap of what the card's script is made of (npm run report:bundle)
    !!process.env.ANALYZE &&
      visualizer({
        filename: 'reports/bundle/treemap.html',
        template: 'treemap',
        gzipSize: true,
        title: `AnkiChess ${pkg.version}`,
      }),
    singletonBundlePlugin(),
  ],
  // anki requires relative paths (./) because files are served locally
  base: './',
  build: {
    minify: true,
    // specific output folder for this build
    outDir: 'dist-anki/collection.media',
    emptyOutDir: true,
    assetsInlineLimit: 204800,
    chunkSizeWarningLimit: 2000,
    // Flatten the assets (do not put them in an /assets folder)
    assetsDir: '',
    rollupOptions: {
      output: {
        format: 'iife',
        // Force the main JS file name
        entryFileNames: `${versionedName}.js`,
        // Force chunk names (if code splitting happens) to start with _
        chunkFileNames: `${versionedName}-[name].js`,
        // Force asset names (images, css, wasm, etc.) to start with _
        assetFileNames: (assetInfo) => {
          // If it's the main CSS file generated from the entry, name it specifically
          if (assetInfo.names.some((n) => n.endsWith('.css'))) {
            return `${versionedName}.css`;
          }
          if (assetInfo.names.some((n) => n.endsWith('.woff2'))) {
            return '_[name][extname]';
          }
          if (assetInfo.names.some((n) => !n.startsWith('_'))) {
            return '_[name][extname]';
          }
          // All other assets (images, fonts) get the prefix
          return '[name][extname]';
        },
      },
    },
  },
}));
