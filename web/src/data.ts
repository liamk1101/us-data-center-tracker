// Loads the published data: from the inlined snapshot global if present, otherwise from data/manifest.json.
import type { Manifest, TrackerData } from './types';

const DATA_BASE = 'data/';

async function getJSON<T>(rel: string): Promise<T> {
  const res = await fetch(DATA_BASE + rel, { cache: 'no-cache' });
  if (!res.ok) throw new Error(`Could not load ${rel} (HTTP ${res.status})`);
  return (await res.json()) as T;
}

function unwrap(data: TrackerData, files: Record<string, unknown>): TrackerData {
  const pick = <T>(key: string, inner: string, fallback: T): T => {
    const v = files[key] as Record<string, unknown> | undefined;
    if (!v) return fallback;
    return ((inner in v ? v[inner] : v) as T) ?? fallback;
  };
  data.projects = pick('projects', 'projects', []);
  data.sources = pick('sources', 'sources', {});
  data.states = pick('states', 'states', {});
  data.changes = pick('changes', 'changes', []);
  data.signals = pick('signals', 'signals', []);
  data.policies = (files.policies as TrackerData['policies']) ?? {};
  data.geoStates = files.geo_states ?? null;
  data.geoCounties = files.geo_counties ?? null;
  return data;
}

export async function loadData(): Promise<TrackerData> {
  const empty = (manifest: Manifest): TrackerData => ({
    manifest,
    projects: [],
    sources: {},
    states: {},
    changes: [],
    signals: [],
    policies: {},
    geoStates: null,
    geoCounties: null,
  });

  const inlined = window.__TRACKER_DATA__;
  if (inlined) return unwrap(empty(inlined.manifest), inlined.files);

  const manifest = await getJSON<Manifest>('manifest.json');
  const files: Record<string, unknown> = {};
  const eager = Object.entries(manifest.files).filter(([k]) => k !== 'geo_counties');
  const results = await Promise.allSettled(eager.map(([, rel]) => getJSON<unknown>(rel)));
  results.forEach((r, i) => {
    const [key] = eager[i];
    if (r.status === 'fulfilled') files[key] = r.value;
    else if (key === 'projects' || key === 'geo_states') throw r.reason;
    else console.warn(`Optional data file ${key} not loaded:`, r.reason);
  });
  return unwrap(empty(manifest), files);
}

export async function loadCounties(data: TrackerData): Promise<unknown | null> {
  if (data.geoCounties) return data.geoCounties;
  const rel = data.manifest.files.geo_counties;
  if (!rel) return null;
  try {
    data.geoCounties = await getJSON<unknown>(rel);
  } catch (e) {
    console.warn('County boundaries not loaded:', e);
    data.geoCounties = null;
  }
  return data.geoCounties;
}
