// Downloads Census cartographic boundary files (public domain) and converts them to TopoJSON.
//   data/raw/census/<name>/            unzipped shapefiles (gitignored; also used by the Python pipeline)
//   data/published/geo/states.topo.json    object "states",   id = 2-digit state FIPS, props: name, usps
//   data/published/geo/counties.topo.json  object "counties", id = 5-digit county FIPS, props: name, state
// Run: npm run geo
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import AdmZip from 'adm-zip';
import mapshaper from 'mapshaper';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');
const rawDir = path.join(root, 'data', 'raw', 'census');
const outDir = path.join(root, 'data', 'published', 'geo');
const BASE = 'https://www2.census.gov/geo/tiger/GENZ2025/shp/';

// Same User-Agent shape as tracker/config.py user_agent().
function userAgent() {
  const txt = fs.readFileSync(path.join(root, 'config', 'contact.yaml'), 'utf8');
  const get = (k) => (txt.match(new RegExp(`^${k}:\\s*(.+)$`, 'm')) || [])[1]?.trim();
  const email = get('contact_email');
  if (!email || email === 'null') throw new Error('config/contact.yaml has no contact_email');
  const org = get('organization') || 'unknown organization';
  const product = get('user_agent_product') || 'us-data-center-tracker';
  return `${product}/0.1 (+https://github.com/liamk1101/us-data-center-tracker; ${org}; ${email})`;
}

// 50 states + DC (geoAlbersUsa has no projection for the territories).
const TERRITORIES = new Set(['60', '66', '69', '72', '78']);

async function fetchZip(name) {
  const dir = path.join(rawDir, name);
  const shp = path.join(dir, `${name}.shp`);
  if (fs.existsSync(shp)) return shp;
  fs.mkdirSync(dir, { recursive: true });
  const url = `${BASE}${name}.zip`;
  console.log(`download ${url}`);
  const res = await fetch(url, { headers: { 'User-Agent': userAgent() } });
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  fs.writeFileSync(path.join(rawDir, `${name}.zip`), buf);
  new AdmZip(buf).extractAllTo(dir, true);
  return shp;
}

async function main() {
  fs.mkdirSync(outDir, { recursive: true });
  const statesShp = await fetchZip('cb_2025_us_state_20m');
  const countiesShp = await fetchZip('cb_2025_us_county_5m');
  const terr = JSON.stringify([...TERRITORIES]);
  const q = (p) => `"${p.replace(/\\/g, '/')}"`;

  await mapshaper.runCommands(
    `-i ${q(statesShp)} ` +
      `-filter '!${terr}.includes(STATEFP)' ` +
      `-each 'name=NAME, usps=STUSPS, fips=STATEFP' ` +
      `-filter-fields name,usps,fips ` +
      `-rename-layers states ` +
      `-o ${q(path.join(outDir, 'states.topo.json'))} format=topojson id-field=fips quantization=1e5 force`
  );
  await mapshaper.runCommands(
    `-i ${q(countiesShp)} ` +
      `-filter '!${terr}.includes(STATEFP)' ` +
      `-simplify 35% keep-shapes ` +
      `-each 'name=NAMELSAD || NAME, state=STATEFP, fips=GEOID' ` +
      `-filter-fields name,state,fips ` +
      `-rename-layers counties ` +
      `-o ${q(path.join(outDir, 'counties.topo.json'))} format=topojson id-field=fips quantization=1e5 force`
  );
  for (const f of ['states.topo.json', 'counties.topo.json']) {
    const s = fs.statSync(path.join(outDir, f)).size;
    console.log(`${f}: ${(s / 1024).toFixed(0)} KB`);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
