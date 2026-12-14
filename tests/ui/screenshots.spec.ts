// Screenshots of the national view, a state view and a detail panel into web/test-results.
// Run from web/: npm run build && npm run test:ui
import { expect, test, type Page } from '@playwright/test';
import path from 'node:path';

const OUT = path.resolve(__dirname, '..', '..', 'web', 'test-results');

async function ready(page: Page) {
  await page.goto('./');
  await page.waitForSelector('body[data-ready="true"]', { timeout: 30_000 });
  await page.waitForTimeout(400); // first canvas frame
}

/** The state with the most projects, so the state view is never empty. */
async function busiestState(page: Page): Promise<string> {
  return page.evaluate(async () => {
    const r = await fetch('data/projects.json').then((x) => x.json());
    const n: Record<string, number> = {};
    for (const p of r.projects) n[p.state] = (n[p.state] ?? 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1])[0][0];
  });
}

test('national view', async ({ page }) => {
  await ready(page);
  await expect(page.locator('#as-of')).toContainText('Data as of');
  await expect(page.locator('#stats .stat')).toHaveCount(4);
  await expect(page.locator('#footer')).toContainText('ODbL');
  await page.screenshot({ path: path.join(OUT, 'national.png'), fullPage: true });
});

test('state view', async ({ page }) => {
  await ready(page);
  const usps = await busiestState(page);
  await page.selectOption('#bc-jump', usps);
  await page.waitForTimeout(1000); // zoom animation
  await expect(page.locator('#state-panel')).toBeVisible();
  await expect(page.locator('#breadcrumb')).toContainText('United States');
  await expect(page.locator('#state-panel table.projects tbody tr').first()).toBeVisible();
  await page.screenshot({ path: path.join(OUT, `state-${usps}.png`), fullPage: true });

  await page.keyboard.press('Escape');
  await expect(page.locator('#state-panel')).toBeHidden();
});

test('detail panel', async ({ page }) => {
  await ready(page);
  const usps = await busiestState(page);
  await page.selectOption('#bc-jump', usps);
  await page.waitForTimeout(1000);
  await page.locator('#state-panel button.row-open').first().click();
  const detail = page.locator('#detail');
  await expect(detail).toBeVisible();
  await expect(detail.locator('sup.src a').first()).toBeVisible();
  await expect(detail).toContainText('Sources');
  await expect(detail.locator('a', { hasText: 'View site on OpenStreetMap' })).toHaveAttribute('href', /openstreetmap\.org\/\?mlat=/);
  await expect(detail.locator('a', { hasText: 'Report an issue' })).toHaveAttribute('href', /github\.com\/liamk1101\/us-data-center-tracker\/issues\/new\?title=/);
  await page.screenshot({ path: path.join(OUT, 'detail.png') });

  await page.keyboard.press('Escape');
  await expect(detail).toBeHidden();
});

test('stopped project detail', async ({ page }) => {
  await ready(page);
  await page.selectOption('#bc-jump', 'MA');
  await page.waitForTimeout(1000);
  const row = page.locator('#state-panel table.projects tbody tr', { hasText: 'Westfield' }).first();
  await row.locator('button.row-open').click();
  const detail = page.locator('#detail');
  await expect(detail).toBeVisible();
  await expect(detail).toContainText('Stopped');
  await expect(detail).toContainText('Oct 13, 2026');
  await expect(detail).toContainText('$3');
  await page.screenshot({ path: path.join(OUT, 'stopped-detail.png') });
});

test('mixed-status campus note', async ({ page }) => {
  await ready(page);
  await page.selectOption('#bc-jump', 'VA');
  await page.waitForTimeout(1000);
  await page.locator('#search').fill('PowerHouse Pacific Building 1');
  await page.waitForTimeout(600); // filter debounce
  const row = page.locator('#state-panel table.projects tbody tr', { hasText: 'PowerHouse Pacific Building 1' }).first();
  await row.locator('button.row-open').click();
  const detail = page.locator('#detail');
  await expect(detail).toBeVisible();
  await expect(detail.locator('.conflict')).toContainText('Sources differ.');
  await expect(detail.locator('.conflict')).toContainText('Under construction');
  await page.screenshot({ path: path.join(OUT, 'conflict-detail.png') });
});
