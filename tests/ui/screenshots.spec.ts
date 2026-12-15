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

test('latest signals and national context', async ({ page }) => {
  await ready(page);
  const m = await page.evaluate(() => fetch('data/manifest.json').then((r) => r.json()));
  const signals = (await page.evaluate(() => fetch('data/signals.json').then((r) => r.json()))).signals;
  if (m.context?.census_c30) await expect(page.locator('#stats')).toContainText('Census');
  await page.click('#btn-signals');
  const modal = page.locator('#modal');
  await expect(modal).toContainText('unverified');
  await expect(modal.locator('ul.plain > li')).toHaveCount(Math.min(300, signals.length));
  await page.screenshot({ path: path.join(OUT, 'signals.png') });
  const tracked = signals.filter((s: { matched_project_ids: string[] }) => s.matched_project_ids.length > 0);
  await modal.locator('button[data-only="tracked"]').click();
  await expect(modal.locator('ul.plain > li')).toHaveCount(Math.min(300, tracked.length));
  if (tracked.length) {
    await modal.locator('button[data-open]').first().click();
    await expect(page.locator('#detail')).toContainText('Unverified signals');
    await page.locator('#detail section.signals').scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(OUT, 'detail-signals.png') });
  }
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

test('records sharing one point open from a numbered marker', async ({ page }) => {
  await ready(page);
  // The point shared by the most records, from the published data.
  const shared = await page.evaluate(async () => {
    const r = await fetch('data/projects.json').then((x) => x.json());
    const g = new Map<string, { id: string; state: string }[]>();
    for (const p of r.projects) {
      const k = `${p.lat.toFixed(5)},${p.lon.toFixed(5)}`;
      g.set(k, [...(g.get(k) ?? []), { id: p.id, state: p.state }]);
    }
    return [...g.values()].sort((a, b) => b.length - a.length)[0];
  });
  expect(shared.length).toBeGreaterThan(1);
  await page.selectOption('#bc-jump', shared[0].state);
  await page.waitForTimeout(1200); // zoom animation
  await page.locator('#map').scrollIntoViewIfNeeded();
  const at = await page.evaluate((id) => (window as any).__tracker.map.screenPoint(id), shared[0].id);
  // The marker counts only records that pass the current filters.
  expect(at.count).toBeGreaterThan(1);
  expect(at.count).toBeLessThanOrEqual(shared.length);

  await page.mouse.move(at.x, at.y);
  await expect(page.locator('#tooltip')).toContainText(`${at.count} projects at this point`);
  await page.screenshot({ path: path.join(OUT, 'stack-marker.png') });

  await page.mouse.click(at.x, at.y);
  const modal = page.locator('#modal');
  await expect(modal).toBeVisible();
  const items = modal.locator('button[data-open]');
  await expect(items).toHaveCount(at.count);
  await page.screenshot({ path: path.join(OUT, 'stack-list.png') });

  const last = items.last();
  const name = (await last.innerText()).trim();
  await last.click();
  await expect(modal).toBeHidden();
  await expect(page.locator('#detail')).toContainText(name);
});

test('risk breakdown and policy card', async ({ page }) => {
  await ready(page);
  // The riskiest project in the published data, whatever it is today.
  const top = await page.evaluate(async () => {
    const r = await fetch('data/projects.json').then((x) => x.json());
    const scored = r.projects.filter((p: any) => p.risk_score != null);
    return {
      best: scored.sort((a: any, b: any) => b.risk_score - a.risk_score)[0],
      notPipeline: r.projects.filter((p: any) => p.risk_score != null && !['planned', 'under_construction'].includes(p.status)).length,
    };
  });
  expect(top.notPipeline).toBe(0);
  const p = top.best;
  await page.selectOption('#bc-jump', p.state);
  await page.waitForTimeout(1000);
  await expect(page.locator('#state-panel')).toContainText('State policy', { ignoreCase: true });
  // The project table stays on screen next to the policy card, and the list opens to show sources.
  const table = page.locator('#state-panel .table-wrap');
  await expect(table.locator('button.row-open').first()).toBeInViewport();
  await page.screenshot({ path: path.join(OUT, 'policy-card.png'), fullPage: true });
  const actions = page.locator('#state-panel details').first();
  await actions.locator('summary').click();
  await expect(actions.locator('a').first()).toBeVisible();
  await page.screenshot({ path: path.join(OUT, 'policy-open.png'), fullPage: true });
  await page.evaluate((id) => (window as any).__tracker.openProject(id), p.id);
  const risk = page.locator('#detail section', { hasText: 'Risk breakdown' }).last();
  await expect(risk).toContainText(`score ${Math.round(p.risk_score)} / 100`);
  await expect(risk).toContainText('not a probability');
  // Every factor row cites at least one source.
  const rows = risk.locator('table.mini tbody tr');
  await expect(rows).toHaveCount(p.risk_components.length);
  for (let i = 0; i < p.risk_components.length; i++) await expect(rows.nth(i).locator('sup.src a').first()).toBeAttached();
  await risk.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(OUT, 'risk-breakdown.png') });
});

test('phone layout: nothing covers the state panel', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await ready(page);
  const st = await busiestState(page);
  await page.selectOption('#bc-jump', st);
  await page.waitForTimeout(1000);
  const box = async (sel: string) => (await page.locator(sel).boundingBox())!;
  const [map, panel, footer] = [await box('.map-wrap'), await box('#state-panel'), await box('#footer')];
  expect(panel.y).toBeGreaterThanOrEqual(map.y + map.height);
  expect(footer.y).toBeGreaterThanOrEqual(panel.y + panel.height);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.screenshot({ path: path.join(OUT, 'phone-state.png'), fullPage: true });
});
