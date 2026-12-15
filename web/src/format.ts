import type { Project, RiskTier, Status } from './types';

export const NOT_DISCLOSED = 'Not disclosed';

export const STATUS_LABEL: Record<Status, string> = {
  operating: 'Existing',
  under_construction: 'Under construction',
  planned: 'Planned',
  stopped: 'Stopped',
};
export const STATUS_LONG: Record<Status, string> = {
  operating: 'Existing (operating)',
  under_construction: 'Under construction',
  planned: 'Planned',
  stopped: 'Stopped (denied, withdrawn or cancelled)',
};

// Status colors come from CSS variables so the palette is changed in one place (styles.css).
export function cssVar(name: string, fallback: string): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}
export function statusColor(s: Status): string {
  switch (s) {
    case 'operating':
      return cssVar('--c-existing', '#5b6b7f');
    case 'under_construction':
      return cssVar('--c-construction', '#d08a0e');
    case 'planned':
      return cssVar('--c-planned', '#2f6fd6');
    default:
      return cssVar('--c-stopped', '#8a929c');
  }
}

export const TIER_LABEL: Record<RiskTier, string> = {
  low: 'Low',
  elevated: 'Elevated',
  high: 'High',
  critical: 'Critical',
};
export const TIER_ORDER: Record<RiskTier, number> = { low: 0, elevated: 1, high: 2, critical: 3 };

export function esc(s: unknown): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function fmtUSD(n: number | null | undefined, digits = 1): string {
  if (n == null || !isFinite(n)) return NOT_DISCLOSED;
  const a = Math.abs(n);
  if (a >= 1e12) return `$${(n / 1e12).toFixed(digits)}T`;
  if (a >= 1e9) return `$${(n / 1e9).toFixed(digits)}B`;
  if (a >= 1e6) return `$${(n / 1e6).toFixed(a >= 1e8 ? 0 : digits)}M`;
  if (a >= 1e3) return `$${(n / 1e3).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
}

export function fmtInt(n: number | null | undefined): string {
  if (n == null || !isFinite(n)) return NOT_DISCLOSED;
  return Math.round(n).toLocaleString('en-US');
}

export function fmtNum(n: number | null | undefined, maxFrac = 1): string {
  if (n == null || !isFinite(n)) return NOT_DISCLOSED;
  return n.toLocaleString('en-US', { maximumFractionDigits: maxFrac });
}

export function fmtMW(n: number | null | undefined): string {
  if (n == null || !isFinite(n)) return NOT_DISCLOSED;
  return `${fmtNum(n, n < 10 ? 1 : 0)} MW`;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function parseDate(s: string | null | undefined): Date | null {
  if (!s) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  if (m && s.length <= 10) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  const d = new Date(s);
  return isNaN(d.getTime()) ? null : d;
}

export function fmtDate(s: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return NOT_DISCLOSED;
  // A plain date is shown as written. A timestamp (retrieval, change log) is shown in the viewer's
  // time zone, like the "Data as of" time in the header.
  if (s && s.length > 10) return `${MONTHS[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
  return `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}

/** A date stated only to the month or year is shown that way ("Mar 2028", "2028"); no day is implied. */
export function fmtDateP(s: string | null | undefined, precision: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return NOT_DISCLOSED;
  if (precision === 'year') return `${d.getUTCFullYear()}`;
  if (precision === 'month') return `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
  return fmtDate(s);
}

export function fmtDateTime(s: string | null | undefined): string {
  if (!s) return 'unknown';
  const d = new Date(s);
  if (isNaN(d.getTime())) return s;
  return d.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  });
}

export function humanize(s: string | null | undefined): string {
  if (!s) return '';
  const t = s.replace(/_/g, ' ');
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function projectMW(p: Project): number | null {
  return p.mw_facility ?? p.mw_it ?? null;
}

export function displayName(p: Project): string {
  if (p.name) return p.name;
  const who = p.operator || p.owner || p.developer;
  const where = p.municipality || p.county || p.state;
  if (who) return `${who} data center${where ? `, ${where}` : ''}`;
  return `Unnamed data center${where ? `, ${where}` : ''}`;
}

export function placeLine(p: Project): string {
  return [p.municipality, p.county, p.state].filter(Boolean).join(', ');
}

/** The narrowest place that all of these records share. */
export function sharedPlace(ps: Project[]): string {
  const same = (f: (p: Project) => string) => ps.every((p) => f(p) === f(ps[0]));
  if (same(placeLine)) return placeLine(ps[0]);
  const county = (p: Project) => [p.county, p.state].filter(Boolean).join(', ');
  return same(county) ? county(ps[0]) : ps[0].state;
}

/** "13 planned, 1 stopped", pipeline first. */
export function statusCounts(ps: Project[]): string {
  const order: Status[] = ['planned', 'under_construction', 'operating', 'stopped'];
  return order
    .map((s) => [ps.filter((p) => p.status === s).length, STATUS_LABEL[s].toLowerCase()] as const)
    .filter(([n]) => n > 0)
    .map(([n, label]) => `${n} ${label}`)
    .join(', ');
}
