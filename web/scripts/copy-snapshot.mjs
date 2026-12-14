// Snapshot build: copy dist-snapshot/index.html to <repo>/snapshots/tracker_snapshot_YYYY-MM-DD.html.
// The date is the data's as-of date (manifest.data_as_of), falling back to today.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const web = path.resolve(here, '..');
const root = path.resolve(web, '..');
const src = path.join(web, 'dist-snapshot', 'index.html');
if (!fs.existsSync(src)) {
  console.error('dist-snapshot/index.html not found');
  process.exit(1);
}
let date = new Date().toISOString().slice(0, 10);
try {
  const m = JSON.parse(fs.readFileSync(path.join(root, 'data', 'published', 'manifest.json'), 'utf8'));
  const d = m.data_as_of || m.generated_at;
  if (d) date = String(d).slice(0, 10);
} catch {
  /* keep today */
}
const outDir = path.join(root, 'snapshots');
fs.mkdirSync(outDir, { recursive: true });
const out = path.join(outDir, `tracker_snapshot_${date}.html`);
fs.copyFileSync(src, out);
console.log(`snapshot: ${path.relative(root, out)} (${(fs.statSync(out).size / 1e6).toFixed(2)} MB)`);
