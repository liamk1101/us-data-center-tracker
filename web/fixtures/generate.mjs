// Generates FAKE development data in web/fixtures/data (never used by builds; see vite.config.ts).
// Every name says "Fixture" so it can never be mistaken for real data.
// Run: npm run fixtures   then   npm run dev:fixtures
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const out = path.join(here, 'data');
fs.mkdirSync(out, { recursive: true });

let seed = 42;
const rnd = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
const pick = (a) => a[Math.floor(rnd() * a.length)];

// rough lon/lat boxes inside a few states
const BOXES = {
  VA: [-79.5, 37.0, -76.5, 39.0], TX: [-101, 29.5, -95.5, 33.5], GA: [-85, 31.5, -82, 34.5], OH: [-84.5, 39.2, -81, 41.5],
  AZ: [-113.5, 32.2, -110, 35], PA: [-80, 40, -75.5, 41.8], IL: [-90, 38.5, -88, 42], OR: [-123, 43, -120, 45.5],
  AK: [-150.5, 61, -149, 61.5], HI: [-158.2, 21.3, -157.7, 21.6],
};
const STATUSES = ['operating', 'operating', 'operating', 'under_construction', 'planned', 'planned', 'stopped'];
const TIERS = [null, 'low', 'elevated', 'high', 'critical'];

const sources = {
  'fx-src-1': { id: 'fx-src-1', url: 'https://example.org/fixture-1', publisher: 'Fixture Publisher', title: 'Fixture document one', pub_date: '2026-11-01', retrieved_at: '2026-12-14T12:00:00Z', tier: 1, license: null, evidence_excerpt: null, kind: 'document' },
  'fx-src-2': { id: 'fx-src-2', url: 'https://example.org/fixture-2', publisher: 'Fixture Dataset', title: 'Fixture dataset', pub_date: '2026-11-02', retrieved_at: '2026-12-14T12:00:00Z', tier: 2, license: 'ODbL-1.0', evidence_excerpt: null, kind: 'dataset' },
};

const projects = [];
let n = 0;
const N = Number(process.argv[2] || 3000);
for (let i = 0; i < N; i++) {
  const st = pick(Object.keys(BOXES));
  const [x0, y0, x1, y1] = BOXES[st];
  const status = pick(STATUSES);
  const pipeline = status === 'planned' || status === 'under_construction';
  const tier = pipeline ? pick(TIERS) : null;
  const mw = rnd() < 0.4 ? Math.round(rnd() * 900) : null;
  const cost = pipeline && rnd() < 0.3 ? Math.round(rnd() * 10) * 1e9 : null;
  const approx = rnd() < 0.1;
  n++;
  const p = {
    id: `fx-${String(n).padStart(5, '0')}`,
    name: `Fixture Campus ${n}`,
    developer: `Fixture Developer ${1 + (n % 7)}`,
    lat: y0 + rnd() * (y1 - y0),
    lon: x0 + rnd() * (x1 - x0),
    location_precision: approx ? 'municipality' : 'exact',
    location_approximate: approx,
    municipality: `Fixtureville ${1 + (n % 20)}`,
    state: st,
    status,
    status_detail: status === 'stopped' ? 'Fixture: rezoning denied' : null,
    decision_date: status === 'stopped' ? '2026-10-15' : null,
    mw_facility: mw,
    cost_disclosed_usd: cost,
    cost_basis: cost ? 'Fixture: whole campus' : null,
    cost_estimate_usd: !cost && rnd() < 0.1 ? 1.5e9 : null,
    cost_estimate_by: null,
    risk_tier: tier,
    risk_score: tier ? { low: 10, elevated: 30, high: 60, critical: 85 }[tier] : null,
    data_completeness: tier ? Math.round(rnd() * 100) / 100 : null,
    risk_components: tier ? [{ factor: 'fixture_factor', group: 'local', points: 20, evidence_source_ids: ['fx-src-1'], note: null }] : [],
    signals: [],
    field_sources: { name: ['fx-src-2'], lat: ['fx-src-2'], lon: ['fx-src-2'], status: ['fx-src-1'], state: ['fx-src-2'], location_precision: ['fx-src-2'] },
    sources: ['fx-src-1', 'fx-src-2'],
  };
  if (p.cost_estimate_usd) {
    p.cost_estimate_by = 'Fixture Estimator';
    p.field_sources.cost_estimate_usd = ['fx-src-2'];
  }
  if (mw) p.field_sources.mw_facility = ['fx-src-2'];
  if (cost) p.field_sources.cost_disclosed_usd = ['fx-src-1'];
  projects.push(p);
}
projects[0].conflicts = [{ field: 'name', values: [{ value: 'Fixture Campus 1', source_id: 'fx-src-2' }, { value: 'Fixture Campus One', source_id: 'fx-src-1' }], displayed_source_id: 'fx-src-2', note: 'sources differ' }];

const write = (f, o) => fs.writeFileSync(path.join(out, f), JSON.stringify(o));
write('projects.json', { projects });
write('sources.json', { sources });
write('states.json', { states: {} });
write('changes.json', { changes: [{ date: '2026-12-13T12:00:00Z', project_id: 'fx-00001', field: 'status', old: 'planned', new: 'under_construction', source_id: 'fx-src-1', applied_by: 'pipeline' }] });
write('signals.json', { signals: [] });
write('policies.json', { state_policy: { as_of: null, states: {} }, local: [] });
write('manifest.json', {
  schema_version: 1,
  generated_at: '2026-12-14T12:00:00Z',
  data_as_of: '2026-12-14T12:00:00Z',
  last_checked: '2026-12-14T12:00:00Z',
  files: {
    projects: 'projects.json', sources: 'sources.json', states: 'states.json', changes: 'changes.json',
    signals: 'signals.json', policies: 'policies.json', geo_states: 'geo/states.topo.json', geo_counties: 'geo/counties.topo.json',
  },
  attribution: [{ text: 'FIXTURE DATA — not real', url: null }],
});
console.log(`wrote ${projects.length} fixture projects to ${path.relative(process.cwd(), out)}`);
