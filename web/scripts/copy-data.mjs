// Pages build: copy ../data/published into <outDir>/data so the site loads data/manifest.json at runtime.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const web = path.resolve(here, '..');
const outDir = path.resolve(web, process.argv[2] || 'dist');
const published = path.resolve(web, '..', 'data', 'published');

if (!fs.existsSync(path.join(published, 'manifest.json'))) {
  console.error('data/published/manifest.json is missing: run the pipeline publish step first.');
  process.exit(1);
}
const dest = path.join(outDir, 'data');
fs.rmSync(dest, { recursive: true, force: true });
fs.cpSync(published, dest, { recursive: true, filter: (src) => !src.endsWith('.gitkeep') });
let bytes = 0;
const walk = (d) => {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p);
    else bytes += fs.statSync(p).size;
  }
};
walk(dest);
console.log(`copied data/published -> ${path.relative(web, dest)} (${(bytes / 1e6).toFixed(2)} MB)`);
