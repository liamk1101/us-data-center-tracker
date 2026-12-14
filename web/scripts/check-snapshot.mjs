// Opens the newest snapshot from file:// with all network requests blocked, and checks it renders.
// Run from web/: node scripts/check-snapshot.mjs   (uses the installed Edge; PW_CHANNEL=chrome to switch)
import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const dir = path.join(root, 'snapshots');
const file = fs.readdirSync(dir).filter((f) => /^tracker_snapshot_.*\.html$/.test(f)).sort().pop();
if (!file) throw new Error('no snapshot in snapshots/');
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || 'msedge' });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const external = [];
await page.route('**/*', (route) => {
  const u = route.request().url();
  if (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('blob:')) return route.continue();
  external.push(u);
  return route.abort();
});
const errors = [];
page.on('pageerror', (e) => errors.push(String(e)));
await page.goto(pathToFileURL(path.join(dir, file)).href);
await page.waitForSelector('body[data-ready="true"]', { timeout: 20000 });
await page.waitForTimeout(500);
const stats = await page.locator('#stats .stat-value').allTextContents();
const usps = await page.evaluate(() => {
  const n = {};
  for (const p of window.__TRACKER_DATA__.files.projects.projects) n[p.state] = (n[p.state] ?? 0) + 1;
  return Object.entries(n).sort((a, b) => b[1] - a[1])[0][0];
});
await page.selectOption('#bc-jump', usps);
await page.waitForTimeout(1200);
const counties = await page.locator('path.county').count();
await page.locator('#state-panel button.row-open').first().click();
const detailTitle = await page.locator('#detail-title').textContent();
const out = path.join(root, 'web', 'test-results');
fs.mkdirSync(out, { recursive: true });
await page.screenshot({ path: path.join(out, 'snapshot-offline.png') });
await browser.close();
console.log(JSON.stringify({ file, stats, state: usps, counties, detailTitle, external, errors }, null, 1));
if (errors.length || external.length || !counties) process.exit(1);
