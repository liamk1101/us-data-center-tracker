// Dev only: copy ../data/published (or web/fixtures with --fixtures) into web/public/data.
// web/public is never used by builds (vite.config.ts sets publicDir: false for build).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const web = path.resolve(here, '..');
const published = path.resolve(web, '..', 'data', 'published');
const fixtures = path.join(web, 'fixtures', 'data');
const dest = path.join(web, 'public', 'data');
const useFixtures = process.argv.includes('--fixtures');

fs.rmSync(dest, { recursive: true, force: true });
fs.mkdirSync(dest, { recursive: true });

if (useFixtures) {
  if (!fs.existsSync(path.join(fixtures, 'manifest.json'))) {
    console.error('No fixtures yet: run `npm run fixtures` first.');
    process.exit(1);
  }
  fs.cpSync(fixtures, dest, { recursive: true });
  // geo comes from the real (public-domain) boundary files
  fs.cpSync(path.join(published, 'geo'), path.join(dest, 'geo'), { recursive: true });
  console.log('synced FIXTURES into public/data (dev only)');
} else {
  if (!fs.existsSync(path.join(published, 'manifest.json'))) {
    console.warn('data/published/manifest.json not found yet. Use `npm run dev:fixtures` until the pipeline has published.');
  }
  fs.cpSync(published, dest, { recursive: true });
  console.log('synced data/published into public/data');
}
