import fs from 'node:fs';
import path from 'node:path';
import { defineConfig, type Plugin } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

const published = path.resolve(__dirname, '..', 'data', 'published');

// Snapshot mode only: inline data/published (never fixtures) as window.__TRACKER_DATA__.
function inlineTrackerData(): Plugin {
  return {
    name: 'inline-tracker-data',
    transformIndexHtml(html) {
      const manifestPath = path.join(published, 'manifest.json');
      if (!fs.existsSync(manifestPath)) {
        throw new Error(`No ${manifestPath}: run the pipeline's publish step before building the snapshot.`);
      }
      const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
      const files: Record<string, unknown> = {};
      for (const [key, rel] of Object.entries(manifest.files ?? {})) {
        const p = path.join(published, rel as string);
        if (fs.existsSync(p)) files[key] = JSON.parse(fs.readFileSync(p, 'utf8'));
      }
      const payload = JSON.stringify({ manifest, files }).replace(/</g, '\\u003c');
      return html.replace('<!--tracker-data-->', `<script>window.__TRACKER_DATA__=${payload};</script>`);
    },
  };
}

export default defineConfig(({ command, mode }) => {
  const snapshot = mode === 'snapshot';
  return {
    base: './',
    // public/ only holds dev data synced by scripts/sync-data.mjs; builds never copy it.
    publicDir: command === 'serve' ? 'public' : false,
    plugins: snapshot ? [inlineTrackerData(), viteSingleFile()] : [],
    build: {
      outDir: snapshot ? 'dist-snapshot' : 'dist',
      emptyOutDir: true,
      target: 'es2020',
      reportCompressedSize: false,
    },
    preview: { port: 4173 },
  };
});
