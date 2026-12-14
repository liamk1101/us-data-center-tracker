// Filtering and the stats bar. All numbers are recomputed from the records, so they always match them.
import { projectMW, TIER_ORDER } from './format';
import type { Project, RiskTier, Status } from './types';

export type TierFilter = RiskTier | 'unscored';
export type ActiveStatus = Exclude<Status, 'stopped'>;

export interface Filters {
  statuses: Set<ActiveStatus>;
  showStopped: boolean;
  tiers: Set<TierFilter>;
  developer: string;
  mwMin: number | null;
  mwMax: number | null;
  cost: 'any' | 'yes' | 'no';
  search: string;
  includeEstimates: boolean;
}

export function defaultFilters(): Filters {
  return {
    statuses: new Set<ActiveStatus>(['operating', 'under_construction', 'planned']),
    showStopped: true,
    tiers: new Set<TierFilter>(['low', 'elevated', 'high', 'critical', 'unscored']),
    developer: '',
    mwMin: null,
    mwMax: null,
    cost: 'any',
    search: '',
    includeEstimates: false,
  };
}

export const isPipeline = (p: Project) => p.status === 'planned' || p.status === 'under_construction';

export function hasRiskRing(p: Project): boolean {
  return isPipeline(p) && !!p.risk_tier && p.risk_tier !== 'low';
}

export function limitedData(p: Project, threshold: number): boolean {
  return p.data_completeness != null && p.data_completeness < threshold;
}

function searchText(p: Project): string {
  return [
    p.name,
    ...(p.aliases ?? []),
    p.developer,
    p.operator,
    p.owner,
    p.municipality,
    p.county,
    p.address,
    p.state,
  ]
    .filter(Boolean)
    .join(' \u0001 ')
    .toLowerCase();
}

const textCache = new WeakMap<Project, string>();
function cachedText(p: Project): string {
  let t = textCache.get(p);
  if (t === undefined) {
    t = searchText(p);
    textCache.set(p, t);
  }
  return t;
}

/** Filters except the stopped visibility toggle and the state selection. */
export function matchesFilters(p: Project, f: Filters): boolean {
  if (p.status !== 'stopped' && !f.statuses.has(p.status)) return false;
  const tier: TierFilter = p.risk_tier ?? 'unscored';
  if (!f.tiers.has(tier)) return false;
  if (f.developer) {
    const d = f.developer.toLowerCase();
    const who = [p.developer, p.operator, p.owner].filter(Boolean).join(' ').toLowerCase();
    if (!who.includes(d)) return false;
  }
  if (f.mwMin != null || f.mwMax != null) {
    const mw = projectMW(p);
    if (mw == null) return false;
    if (f.mwMin != null && mw < f.mwMin) return false;
    if (f.mwMax != null && mw > f.mwMax) return false;
  }
  if (f.cost === 'yes' && p.cost_disclosed_usd == null) return false;
  if (f.cost === 'no' && p.cost_disclosed_usd != null) return false;
  if (f.search) {
    const words = f.search.toLowerCase().split(/\s+/).filter(Boolean);
    const t = cachedText(p);
    if (!words.every((w) => t.includes(w))) return false;
  }
  return true;
}

export function filtersActive(f: Filters): boolean {
  const d = defaultFilters();
  return (
    f.statuses.size !== d.statuses.size ||
    f.tiers.size !== d.tiers.size ||
    !!f.developer ||
    f.mwMin != null ||
    f.mwMax != null ||
    f.cost !== 'any' ||
    !!f.search ||
    !f.showStopped
  );
}

export interface Stats {
  existing: number;
  underConstruction: number;
  planned: number;
  pipeline: number;
  costDisclosed: number;
  costDisclosedCount: number;
  costEstimateAdded: number;
  costEstimateCount: number;
  mwTotal: number;
  mwCount: number;
  activeCount: number;
  stoppedLast12m: number;
  stoppedTotal: number;
  highOrCritical: number;
  scoredPipeline: number;
}

/** projects: already filtered (filters + state), stopped included regardless of the visibility toggle. */
export function computeStats(projects: Project[], asOf: Date): Stats {
  const s: Stats = {
    existing: 0,
    underConstruction: 0,
    planned: 0,
    pipeline: 0,
    costDisclosed: 0,
    costDisclosedCount: 0,
    costEstimateAdded: 0,
    costEstimateCount: 0,
    mwTotal: 0,
    mwCount: 0,
    activeCount: 0,
    stoppedLast12m: 0,
    stoppedTotal: 0,
    highOrCritical: 0,
    scoredPipeline: 0,
  };
  const today = asOf.toISOString().slice(0, 10);
  const cut = new Date(asOf.getTime() - 365 * 864e5).toISOString().slice(0, 10);
  for (const p of projects) {
    if (p.status === 'stopped') {
      s.stoppedTotal++;
      const d = p.decision_date ? p.decision_date.slice(0, 10) : null;
      if (d && d >= cut && d <= today) s.stoppedLast12m++;
      continue;
    }
    s.activeCount++;
    if (p.status === 'operating') s.existing++;
    else if (p.status === 'under_construction') s.underConstruction++;
    else if (p.status === 'planned') s.planned++;
    const mw = projectMW(p);
    if (mw != null) {
      s.mwTotal += mw;
      s.mwCount++;
    }
    if (isPipeline(p)) {
      s.pipeline++;
      if (p.cost_disclosed_usd != null) {
        s.costDisclosed += p.cost_disclosed_usd;
        s.costDisclosedCount++;
      } else if (p.cost_estimate_usd != null) {
        s.costEstimateAdded += p.cost_estimate_usd;
        s.costEstimateCount++;
      }
      if (p.risk_tier) {
        s.scoredPipeline++;
        if (TIER_ORDER[p.risk_tier] >= TIER_ORDER.high) s.highOrCritical++;
      }
    }
  }
  return s;
}

export type SortKey = 'risk' | 'name' | 'status' | 'mw' | 'cost' | 'municipality';

export function sortProjects(list: Project[], key: SortKey, dir: 1 | -1, nameOf: (p: Project) => string): Project[] {
  const val = (p: Project): number | string | null => {
    switch (key) {
      case 'risk':
        return p.risk_score ?? null;
      case 'name':
        return nameOf(p).toLowerCase();
      case 'status':
        return p.status;
      case 'mw':
        return projectMW(p);
      case 'cost':
        return p.cost_disclosed_usd ?? null;
      case 'municipality':
        return (p.municipality || p.county || '').toLowerCase() || null;
    }
  };
  return [...list].sort((a, b) => {
    const va = val(a);
    const vb = val(b);
    if (va == null && vb == null) return nameOf(a).localeCompare(nameOf(b));
    if (va == null) return 1; // nulls last in both directions
    if (vb == null) return -1;
    if (va < vb) return -1 * dir;
    if (va > vb) return 1 * dir;
    return nameOf(a).localeCompare(nameOf(b));
  });
}
