// Detail panel for one project (brief 5.4). Every verified fact carries a superscript link to its source.
import {
  displayName,
  esc,
  factorLabel,
  fmtDate,
  fmtDateP,
  fmtInt,
  fmtMW,
  fmtNum,
  fmtUSD,
  humanize,
  INPUT_LABEL,
  NOT_DISCLOSED,
  placeLine,
  policyLabel,
  policyWhen,
  STATUS_LONG,
  TIER_LABEL,
} from './format';
import { limitedData } from './model';
import type { ChangeEntry, PolicyAction, Project, Signal, Source, TrackerData } from './types';

const REPO = 'https://github.com/liamk1101/us-data-center-tracker';

export function osmLink(p: Project): string {
  const lat = p.lat.toFixed(6);
  const lon = p.lon.toFixed(6);
  return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}`;
}

export function issueLink(p: Project): string {
  const title = encodeURIComponent(`Data issue: ${displayName(p)} (${p.id})`);
  const body = encodeURIComponent(
    `Project: ${displayName(p)}\nID: ${p.id}\nState: ${p.state}\n\nWhat is wrong, and a source that shows the correct value:\n`
  );
  return `${REPO}/issues/new?title=${title}&body=${body}`;
}

class Cite {
  order: string[] = [];
  private index = new Map<string, number>();
  constructor(private p: Project, private sources: Record<string, Source>) {
    const seed = [...(p.sources ?? [])];
    for (const ids of Object.values(p.field_sources ?? {})) seed.push(...ids);
    for (const x of p.permits ?? []) seed.push(x.source_id);
    for (const x of p.litigation ?? []) seed.push(x.source_id);
    for (const c of p.risk_components ?? []) seed.push(...c.evidence_source_ids);
    for (const sid of seed) this.num(sid);
  }
  num(sid: string): number {
    let n = this.index.get(sid);
    if (n == null) {
      this.order.push(sid);
      n = this.order.length;
      this.index.set(sid, n);
    }
    return n;
  }
  url(sid: string): string {
    return this.p.source_locators?.[sid] ?? this.sources[sid]?.url ?? '#';
  }
  label(sid: string): string {
    const s = this.sources[sid];
    if (!s) return sid;
    return [s.publisher, s.title, s.pub_date ? fmtDateP(s.pub_date, s.pub_date_precision) : null].filter(Boolean).join(' — ');
  }
  sup(ids: string[] | undefined | null): string {
    if (!ids || !ids.length) return '';
    const links = [...new Set(ids)]
      .map((sid) => {
        const n = this.num(sid);
        return `<a href="${esc(this.url(sid))}" target="_blank" rel="noopener" title="${esc(this.label(sid))}" aria-label="Source ${n}: ${esc(this.label(sid))}">${n}</a>`;
      })
      .join(',');
    return `<sup class="src">${links}</sup>`;
  }
  field(name: string): string {
    return this.sup(this.p.field_sources?.[name]);
  }
}

function row(label: string, valueHtml: string | null | undefined): string {
  if (valueHtml == null || valueHtml === '') return '';
  return `<div class="kv"><dt>${esc(label)}</dt><dd>${valueHtml}</dd></div>`;
}

function section(title: string, rows: string[], extra = ''): string {
  const body = rows.filter(Boolean).join('');
  if (!body && !extra) return '';
  return `<section class="detail-section"><h3>${esc(title)}</h3>${body ? `<dl>${body}</dl>` : ''}${extra}</section>`;
}

function conflictNote(p: Project, field: string, c: Cite): string {
  const conf = (p.conflicts ?? []).find((x) => x.field === field);
  if (!conf) return '';
  const vals = conf.values
    .map((v) => {
      const val =
        typeof v.value === 'number' && /usd/.test(field)
          ? fmtUSD(v.value)
          : field === 'status' && typeof v.value === 'string'
            ? esc(STATUS_LONG[v.value as keyof typeof STATUS_LONG] ?? v.value)
            : esc(v.value ?? NOT_DISCLOSED);
      return `${val}${c.sup([v.source_id])}`;
    })
    .join('; ');
  const note = conf.note ?? '';
  const heading = note.startsWith('buildings') ? 'Buildings in this group differ.' : 'Sources differ.';
  const shown = note.includes('; showing ') ? note.split('; showing ')[1] : 'the most authoritative source';
  return `<div class="conflict" role="note"><strong>${heading}</strong> Values reported: ${vals}. Shown: ${esc(shown)}${c.sup([conf.displayed_source_id])}.</div>`;
}

function val<T>(v: T | null | undefined, f: (x: T) => string, c: Cite, field: string, p: Project): string | null {
  if (v == null || (Array.isArray(v) && v.length === 0)) return null;
  return `${f(v)}${c.field(field)}${conflictNote(p, field, c)}`;
}

function dateVal(p: Project, field: string, c: Cite): string | null {
  const v = (p as unknown as Record<string, string | null | undefined>)[field];
  if (!v) return null;
  const rec = p as unknown as Record<string, string | boolean | null | undefined>;
  const exp = rec[`${field}_is_expected`];
  const prec = rec[`${field}_precision`] as string | null | undefined;
  const tag = exp === true ? '<span class="tag tag-expected">expected</span>' : exp === false ? '<span class="tag">actual</span>' : '';
  return `${fmtDateP(v, prec)} ${tag}${c.field(field)}${conflictNote(p, field, c)}`;
}

function mwBasis(p: Project, c: Cite): string {
  if (!p.mw_basis) return '';
  // cite the basis only when its sources differ from the MW figure's own
  const fs = p.field_sources ?? {};
  const own = new Set([...(fs.mw_facility ?? []), ...(fs.mw_it ?? [])]);
  const basisIds = (fs.mw_basis ?? []).filter((x) => !own.has(x));
  return ` <span class="basis">(${esc(p.mw_basis)}${c.sup(basisIds)})</span>`;
}

const PRECISION_LABEL: Record<string, string> = {
  exact: 'Exact',
  parcel: 'Parcel',
  street: 'Street address',
  municipality: 'Town or city (approximate)',
  county: 'County (approximate)',
};

export function renderDetail(p: Project, data: TrackerData, limitedThreshold: number): string {
  const c = new Cite(p, data.sources);
  const name = displayName(p);
  const fs = p.field_sources ?? {};

  const statusBadge = `<span class="badge badge-${p.status}">${esc(STATUS_LONG[p.status])}</span>`;
  const stopFlag = p.possible_stop
    ? `<span class="badge badge-alert" title="Raised by matching news or government-page signals. Not verified; does not change the status or the risk score.">Possible stop: unverified</span>`
    : '';

  const overview = section('Overview', [
    row('Name', p.name ? `${esc(p.name)}${c.field('name')}` : `<span class="muted">${NOT_DISCLOSED}</span>`),
    row('Also known as', val(p.aliases, (a) => a.map(esc).join('; '), c, 'aliases', p)),
    row('Developer', val(p.developer, esc, c, 'developer', p)),
    row('Operator', val(p.operator, esc, c, 'operator', p)),
    row('Owner', val(p.owner, esc, c, 'owner', p)),
    row('End user', val(p.end_user, esc, c, 'end_user', p)),
  ]);

  const status = section('Status and stage', [
    row('Status', `${esc(STATUS_LONG[p.status])}${c.field('status')}${conflictNote(p, 'status', c)}`),
    row('Detail', val(p.status_detail, esc, c, 'status_detail', p)),
    row('Stage', val(p.stage, humanize, c, 'stage', p)),
    row('Decision date', dateVal(p, 'decision_date', c)),
    row('Status as of', val(p.status_as_of, fmtDate, c, 'status_as_of', p)),
  ]);

  const coord = `${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`;
  const location = section(
    'Location',
    [
      row('Address', val(p.address, esc, c, 'address', p)),
      row('Town or city', val(p.municipality, esc, c, 'municipality', p)),
      row('County', val(p.county, esc, c, 'county', p)),
      row('State', `${esc(p.state)}${c.field('state')}`),
      row('Coordinates', `${coord}${c.sup([...(fs.lat ?? []), ...(fs.lon ?? [])])}`),
      row('Location precision', `${esc(p.location_precision === 'street' && p.location_approximate ? 'On the named road (approximate; no street number)' : PRECISION_LABEL[p.location_precision] ?? p.location_precision)}${c.field('location_precision')}`),
    ],
    `<p class="links"><a href="${esc(osmLink(p))}" target="_blank" rel="noopener">View site on OpenStreetMap ↗</a></p>`
  );

  const cost = section('Cost', [
    row(
      'Disclosed cost',
      p.cost_disclosed_usd != null
        ? `${fmtUSD(p.cost_disclosed_usd)}${c.field('cost_disclosed_usd')}${conflictNote(p, 'cost_disclosed_usd', c)}`
        : `<span class="muted">${NOT_DISCLOSED}</span>`
    ),
    row('Cost basis', val(p.cost_basis, esc, c, 'cost_basis', p)),
    row('Cost announced', val(p.cost_announced_date, (x) => fmtDateP(x, p.cost_announced_date_precision), c, 'cost_announced_date', p)),
    row(
      'Third-party estimate',
      p.cost_estimate_usd != null
        ? `${fmtUSD(p.cost_estimate_usd)} <span class="tag tag-estimate">estimate</span>${c.field('cost_estimate_usd')}${p.cost_estimate_by ? `<div class="basis">By ${esc(p.cost_estimate_by)}</div>` : ''}<div class="hint">Not a disclosed figure. Excluded from the "$ disclosed" total unless the estimates toggle is on.</div>`
        : null
    ),
  ]);

  const capacity = section('Capacity', [
    row('IT capacity', val(p.mw_it, (v) => `${fmtMW(v)}${p.mw_facility == null ? mwBasis(p, c) : ''}`, c, 'mw_it', p)),
    row('Facility power', val(p.mw_facility, (v) => `${fmtMW(v)}${mwBasis(p, c)}`, c, 'mw_facility', p)),
    row('Floor area', val(p.sq_ft, (v) => `${fmtInt(v)} sq ft`, c, 'sq_ft', p)),
    row('Site area', val(p.acres, (v) => `${fmtNum(v)} acres`, c, 'acres', p)),
    row('Buildings', val(p.buildings, (v) => fmtInt(v), c, 'buildings', p)),
  ]);

  const dates = section('Key dates', [
    row('Announced', dateVal(p, 'announced_date', c)),
    row('Application filed', dateVal(p, 'application_date', c)),
    row('Approved', dateVal(p, 'approval_date', c)),
    row('Construction start', dateVal(p, 'construction_start_date', c)),
    row('Construction end', dateVal(p, 'construction_end_date', c)),
  ]);

  const permitsTable = (p.permits ?? []).length
    ? `<table class="mini"><thead><tr><th>Permit</th><th>Agency</th><th>Status</th><th>Date</th></tr></thead><tbody>${(p.permits ?? [])
        .map(
          (x) =>
            `<tr><td>${esc(x.type)}</td><td>${esc(x.agency)}</td><td>${esc(x.status)}${c.sup([x.source_id])}</td><td>${x.date ? fmtDate(x.date) : ''}</td></tr>`
        )
        .join('')}</tbody></table>`
    : '';
  const approvals = section('Approvals and permits', [row('Zoning path', val(p.zoning_path, humanize, c, 'zoning_path', p))], permitsTable);

  const power = section('Power and interconnection', [
    row('Utility', val(p.utility, esc, c, 'utility', p)),
    row('ISO / RTO', val(p.iso_rto, esc, c, 'iso_rto', p)),
    row('Power status', val(p.power_status, humanize, c, 'power_status', p)),
    row('Interconnection', val(p.interconnection_status, esc, c, 'interconnection_status', p)),
    row('Energization', val(p.energization_status, esc, c, 'energization_status', p)),
    row('Site control', val(p.site_control, (x) => (x === 'none' ? 'Land not bought or under contract' : esc(humanize(x))), c, 'site_control', p)),
  ]);

  const litigation = (p.litigation ?? []).length
    ? `<ul class="plain">${(p.litigation ?? [])
        .map((l) => `<li>${esc(l.description)} — ${esc(l.status)}${l.date ? `, ${fmtDate(l.date)}` : ''}${c.sup([l.source_id])}</li>`)
        .join('')}</ul>`
    : '';
  const opposition = section(
    'Opposition and litigation',
    [
      row('Organized opposition', val(p.opposition_groups, (g) => g.map(esc).join('; '), c, 'opposition_groups', p)),
      row('Officials opposed', val(p.officials_opposed, (b) => (b ? 'Yes' : 'No'), c, 'officials_opposed', p)),
      p.prior_denial ? row('Earlier denial or withdrawal', val(p.prior_denial, esc, c, 'prior_denial', p)) : '',
    ],
    litigation ? `<h4>Litigation</h4>${litigation}` : ''
  );

  const local = (data.policies.local ?? []).filter((x) => (p.local_moratorium_ids ?? []).includes(x.id));
  const action = (m: PolicyAction, name: string) => {
    const when = policyWhen(m);
    return `<li>${name}${m.scope ? ` — ${esc(m.scope)}` : ''}${c.sup(m.source_ids)}${when ? `<div class="hint">${esc(when)}</div>` : ''}</li>`;
  };
  const localHtml = local.map((m) => action(m, `<strong>${esc(m.jurisdiction ?? m.id)}</strong>: ${esc(policyLabel(m.policy_type).toLowerCase())}`)).join('');
  const sp = data.states[p.state]?.policy ?? null;
  const stateHtml = !sp
    ? '<p class="muted">State policy not reviewed yet.</p>'
    : sp.actions.length
      ? `<ul class="plain">${sp.actions.map((m) => action(m, `<strong>${esc(policyLabel(m.policy_type))}</strong>`)).join('')}</ul>`
      : `<p class="muted">No statewide pause or tax-incentive change found as of ${fmtDate(sp.as_of)}.</p>`;
  const policy =
    p.status === 'operating'
      ? ''
      : section('Local and state policy', [], `<h4>Local bans, moratoria and ballot measures</h4>${
          localHtml ? `<ul class="plain">${localHtml}</ul>` : '<p class="muted">None on record for this jurisdiction. That is not proof there is none.</p>'
        }<h4>State</h4>${stateHtml}`);

  // Risk
  let riskBody: string;
  if (p.status === 'operating') riskBody = `<p class="muted">n/a — the risk indicator applies only to planned and under-construction projects.</p>`;
  else if (p.status === 'stopped')
    riskBody = `<p>Outcome: <strong>${esc(p.status_detail || 'Stopped')}</strong>${p.decision_date ? ` (${fmtDateP(p.decision_date, p.decision_date_precision)})` : ''}.</p>`;
  else if (p.risk_score == null) riskBody = `<p class="muted">Not scored.</p>`;
  else {
    const comps = [...(p.risk_components ?? [])].sort((a, b) => b.points - a.points);
    const limited = limitedData(p, limitedThreshold) ? ' <span class="tag">limited data</span>' : '';
    riskBody =
      `<p class="risk-head"><span class="risk-tier tier-${p.risk_tier}">${esc(TIER_LABEL[p.risk_tier!] ?? '')}</span> ` +
      `score ${fmtNum(p.risk_score, 0)} / 100${limited}` +
      `${p.data_completeness != null ? ` · data completeness ${Math.round(p.data_completeness * 100)}%` : ''}</p>` +
      `<p class="hint">A rule-based score, not a probability. Every point cites evidence; a fact no source states scores 0.</p>` +
      (comps.length
        ? `<table class="mini"><thead><tr><th>Factor</th><th class="num">Points</th></tr></thead><tbody>${comps
            .map(
              (x) =>
                `<tr><td>${esc(factorLabel(x.factor))}${x.note ? `<div class="hint">${esc(x.note)}</div>` : ''}${c.sup(x.evidence_source_ids)}</td><td class="num">${x.points > 0 ? '+' : ''}${fmtNum(x.points)}</td></tr>`
            )
            .join('')}</tbody></table>`
        : '<p class="muted">No risk factor has a source yet.</p>') +
      ((p.risk_unknown_inputs ?? []).length
        ? `<p class="hint"><strong>Not known:</strong> ${esc((p.risk_unknown_inputs ?? []).map((u) => INPUT_LABEL[u] ?? humanize(u)).join(', '))}. Missing facts are not a sign of low risk.</p>`
        : '');
  }
  const risk = `<section class="detail-section"><h3>Risk breakdown</h3>${riskBody}</section>`;

  // Timeline from the change log
  const changes = data.changes.filter((x) => x.project_id === p.id).sort((a, b) => (a.date < b.date ? 1 : -1));
  const timeline = changes.length
    ? `<section class="detail-section"><h3>Timeline</h3><ol class="timeline">${changes.map((x) => timelineItem(x, c)).join('')}</ol></section>`
    : '';

  // Unverified signals
  const sigs = data.signals.filter((s) => (p.signals ?? []).includes(s.id) || s.matched_project_ids?.includes(p.id));
  const signals = sigs.length
    ? `<section class="detail-section signals"><h3>Unverified signals</h3><p class="hint">News and government-page hits matched to this project by name, company or place. Not verified; they change no fields and add no risk points.</p><ul class="plain">${sigs
        .map((s) => signalItem(s, p.id))
        .join('')}</ul></section>`
    : '';

  // Sources
  const srcList = c.order
    .map((sid, i) => {
      const s = data.sources[sid];
      if (!s) return `<li value="${i + 1}"><span class="muted">${esc(sid)} (source record missing)</span></li>`;
      const loc = p.source_locators?.[sid];
      return `<li value="${i + 1}"><a href="${esc(loc ?? s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>
        <div class="src-meta">${esc(s.publisher)} · ${s.pub_date ? `published ${fmtDateP(s.pub_date, s.pub_date_precision)}` : 'publication date not stated'} · retrieved ${fmtDate(s.retrieved_at)} · Tier ${s.tier}${s.license ? ` · ${esc(s.license)}` : ''}${loc ? ` · <a href="${esc(s.url)}" target="_blank" rel="noopener">dataset</a>` : ''}</div></li>`;
    })
    .join('');
  const sourcesHtml = `<section class="detail-section"><h3>Sources</h3>${srcList ? `<ol class="sources">${srcList}</ol>` : '<p class="muted">No sources.</p>'}</section>`;

  const flags = (p.review_flags ?? []).length
    ? `<p class="hint">Review flags: ${(p.review_flags ?? []).map((f) => esc(humanize(f.split(':')[0]))).join(', ')}</p>`
    : '';

  return `
    <div class="detail-head">
      <div>
        <h2 id="detail-title">${esc(name)}</h2>
        <div class="detail-sub">${statusBadge} ${stopFlag} <span class="muted">${esc(placeLine(p))}</span></div>
      </div>
      <button type="button" class="icon-btn" data-close-detail aria-label="Close details">✕</button>
    </div>
    <div class="detail-body">
      ${overview}${status}${location}${cost}${capacity}${dates}${approvals}${power}${opposition}${policy}${risk}${timeline}${signals}${sourcesHtml}
      <section class="detail-section foot">
        <p>Last verified: ${p.last_verified ? fmtDate(p.last_verified) : '<span class="muted">not yet verified by a research run</span>'}</p>
        ${flags}
        <p><a href="${esc(issueLink(p))}" target="_blank" rel="noopener">Report an issue ↗</a></p>

      </section>
    </div>`;
}

function timelineItem(x: ChangeEntry, c: Cite): string {
  const fmt = (v: unknown) => (v == null || v === '' ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v));
  const what =
    x.field === '(record)'
      ? `Record ${esc(fmt(x.new))}`
      : x.old == null
        ? `${esc(humanize(x.field))} set to ${esc(fmt(x.new))}`
        : `${esc(humanize(x.field))}: ${esc(fmt(x.old))} → ${esc(fmt(x.new))}`;
  return `<li><span class="tl-date">${fmtDate(x.date)}</span> ${what}${x.source_id ? c.sup([x.source_id]) : ''} <span class="muted">(${x.correction ? 'correction of our earlier reading' : esc(humanize(x.applied_by))})</span></li>`;
}

const SIGNAL_CLASS: Record<string, string> = {
  stop: 'reports a stop',
  approval: 'reports an approval',
  construction: 'reports construction',
  policy: 'policy news',
  other: 'other news',
};

/** One signal. `inProject`: shown inside that project's panel. `projectName`: names the matched projects elsewhere. */
export function signalItem(s: Signal, inProject?: string, projectName?: (id: string) => string | null): string {
  const weak = s.matched_project_ids.length && (s.match_confidence ?? 0) < 0.7 ? ' · matched by place or company only' : '';
  const links = inProject
    ? ''
    : s.matched_project_ids
        .map((id) => [id, projectName?.(id)] as const)
        .filter((x): x is readonly [string, string] => !!x[1])
        .map(([id, n]) => ` · <button type="button" class="link" data-open="${esc(id)}">${esc(n)}</button>`)
        .join('');
  const where = !inProject && !links ? (s.place ?? s.state) : null;
  return `<li><span class="tag tag-unverified">unverified</span> <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.headline)}</a>
    <div class="src-meta">${s.kind === 'government_page' ? 'Government page · ' : ''}${esc(s.outlet)} · ${fmtDate(s.date)} · ${esc(SIGNAL_CLASS[s.keyword_class] ?? humanize(s.keyword_class))}${where ? ` · ${esc(where)}` : ''}${links}${weak}${s.status === 'resolved' ? ' · checked by a research run' : ''}</div></li>`;
}
