import './styles.css';
import { loadCounties, loadData } from './data';
import { renderDetail, signalItem } from './detail';
import {
  displayName,
  esc,
  factorLabel,
  fmtDate,
  fmtDateP,
  fmtDateTime,
  fmtInt,
  fmtMW,
  fmtUSD,
  humanize,
  parseDate,
  placeLine,
  policyLabel,
  policyWhen,
  projectMW,
  sharedPlace,
  STATUS_LABEL,
  statusCounts,
  TIER_LABEL,
} from './format';
import { TrackerMap } from './map';
import {
  computeStats,
  defaultFilters,
  filtersActive,
  hasRiskRing,
  limitedData,
  matchesFilters,
  sortProjects,
  type ActiveStatus,
  type Filters,
  type SortKey,
  type TierFilter,
} from './model';
import type { PolicyAction, Project, TrackerData } from './types';

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

class App {
  data!: TrackerData;
  map!: TrackerMap;
  filters: Filters = defaultFilters();
  state: string | null = null;
  selected: Project | null = null;
  sortKey: SortKey = 'risk';
  sortDir: 1 | -1 = -1;
  shadeMoratoria = false;
  asOf = new Date();
  limitedThreshold = 0.5;
  private lastFocus: HTMLElement | null = null;
  private filtered: Project[] = [];

  async start() {
    try {
      this.data = await loadData();
    } catch (e) {
      $('as-of').textContent = 'Data could not be loaded.';
      $('map').innerHTML = `<div class="load-error"><h2>Data could not be loaded</h2><p>${esc((e as Error).message)}</p></div>`;
      throw e;
    }
    const m = this.data.manifest;
    this.asOf = parseDate(m.data_as_of ?? m.generated_at ?? null) ?? new Date();
    this.limitedThreshold = m.risk?.limited_data_threshold ?? 0.5;
    $('as-of').innerHTML = `Data as of <time datetime="${esc(m.data_as_of ?? '')}">${esc(fmtDateTime(m.data_as_of))}</time>${
      m.last_checked && m.last_checked !== m.data_as_of ? ` · last checked ${esc(fmtDateTime(m.last_checked))}` : ''
    }`;

    this.map = new TrackerMap($('map'), this.data.geoStates, {
      onStateClick: (usps) => this.selectState(usps),
      onBackgroundClick: () => {},
      onProjectClick: (p) => this.openDetail(p),
      onStackClick: (members) => this.openStack(members),
      onHover: (members, x, y) => this.showTooltip(members, x, y),
    });
    this.map.setProjects(this.data.projects);

    this.renderFilters();
    this.renderLegend();
    this.renderFooter();
    this.bindHeader();
    this.readHash();
    this.update();

    window.addEventListener('hashchange', () => this.readHash());
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      if (!$('modal').hidden) this.closeModal();
      else if (!$('detail').hidden) this.closeDetail();
      else if (this.state) this.selectState(null);
    });
    // test / debugging hook (no data mutation)
    window.__tracker = {
      selectState: (s: string | null) => this.selectState(s),
      openProject: (id: string) => {
        const p = this.data.projects.find((x) => x.id === id);
        if (p) this.openDetail(p);
      },
      stats: () => this.currentStats(),
      ready: true,
      map: this.map,
    };
    document.body.dataset.ready = 'true';
  }

  // ---------- filtering and stats ----------
  private inState(p: Project) {
    return !this.state || p.state === this.state;
  }

  /** Filtered by filters + state, stopped included (for stats). */
  private statsSet(): Project[] {
    return this.data.projects.filter((p) => this.inState(p) && matchesFilters(p, this.filters));
  }

  currentStats() {
    return computeStats(this.statsSet(), this.asOf);
  }

  update() {
    const statsSet = this.statsSet();
    const nationalFiltered = this.state
      ? this.data.projects.filter((p) => matchesFilters(p, this.filters))
      : statsSet;
    // map shows all states' dots (filtered), stopped per toggle
    this.filtered = nationalFiltered.filter((p) => p.status !== 'stopped' || this.filters.showStopped);
    this.map.setVisible(this.filtered);
    this.renderStats(computeStats(statsSet, this.asOf));
    this.renderBreadcrumb();
    if (this.state) this.renderStatePanel(statsSet);
    $('btn-filters').classList.toggle('active', filtersActive(this.filters));
  }

  // ---------- header ----------
  private bindHeader() {
    const search = $<HTMLInputElement>('search');
    let timer = 0;
    search.addEventListener('input', () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        this.filters.search = search.value.trim();
        this.update();
      }, 120);
    });
    $('btn-changes').addEventListener('click', () => this.openChanges(7));
    $('btn-signals').addEventListener('click', () => this.openSignals());
    const fb = $('btn-filters');
    fb.addEventListener('click', () => {
      const f = $('filters');
      const open = f.hidden;
      f.hidden = !open;
      fb.setAttribute('aria-expanded', String(open));
    });
    $('modal-backdrop').addEventListener('click', () => this.closeModal());
  }

  private readHash() {
    const m = /state=([A-Z]{2})/.exec(location.hash);
    const usps = m ? m[1] : null;
    if (usps !== this.state && (!usps || this.map.stateName(usps))) this.selectState(usps, false);
  }

  // ---------- filters ----------
  private renderFilters() {
    const devs = new Map<string, number>();
    for (const p of this.data.projects) {
      for (const d of [p.developer, p.operator, p.owner]) if (d) devs.set(d, (devs.get(d) ?? 0) + 1);
    }
    const devOptions = [...devs.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 400)
      .map(([d]) => `<option value="${esc(d)}"></option>`)
      .join('');
    const st = (k: ActiveStatus) =>
      `<label class="chk"><input type="checkbox" data-status="${k}" checked /><span class="swatch sw-${k}"></span>${STATUS_LABEL[k]}</label>`;
    const tier = (k: TierFilter, label: string) => `<label class="chk"><input type="checkbox" data-tier="${k}" checked />${label}</label>`;
    $('filters').innerHTML = `
      <fieldset><legend>Status</legend>${st('operating')}${st('under_construction')}${st('planned')}
        <label class="chk"><input type="checkbox" id="f-stopped" checked /><span class="swatch sw-stopped">✕</span>Show stopped</label></fieldset>
      <fieldset><legend>Risk tier</legend>${tier('critical', 'Critical')}${tier('high', 'High')}${tier('elevated', 'Elevated')}${tier('low', 'Low')}${tier('unscored', 'Not scored')}</fieldset>
      <fieldset class="f-dev"><legend>Developer / operator</legend>
        <input type="text" id="f-dev" list="dev-list" placeholder="Any" autocomplete="off" /><datalist id="dev-list">${devOptions}</datalist></fieldset>
      <fieldset class="f-mw"><legend>MW (known only)</legend>
        <input type="number" id="f-mwmin" min="0" step="10" placeholder="Min" aria-label="Minimum MW" />
        <span aria-hidden="true">–</span>
        <input type="number" id="f-mwmax" min="0" step="10" placeholder="Max" aria-label="Maximum MW" /></fieldset>
      <fieldset><legend>Cost disclosed</legend>
        <select id="f-cost"><option value="any">Any</option><option value="yes">Yes</option><option value="no">No</option></select></fieldset>
      <div class="f-actions"><button type="button" class="btn btn-small btn-ghost" id="f-reset">Reset filters</button></div>`;

    const root = $('filters');
    root.querySelectorAll<HTMLInputElement>('input[data-status]').forEach((el) =>
      el.addEventListener('change', () => {
        const k = el.dataset.status as ActiveStatus;
        if (el.checked) this.filters.statuses.add(k);
        else this.filters.statuses.delete(k);
        this.update();
      })
    );
    root.querySelectorAll<HTMLInputElement>('input[data-tier]').forEach((el) =>
      el.addEventListener('change', () => {
        const k = el.dataset.tier as TierFilter;
        if (el.checked) this.filters.tiers.add(k);
        else this.filters.tiers.delete(k);
        this.update();
      })
    );
    $<HTMLInputElement>('f-stopped').addEventListener('change', (e) => {
      this.filters.showStopped = (e.target as HTMLInputElement).checked;
      this.update();
    });
    $<HTMLInputElement>('f-dev').addEventListener('input', (e) => {
      this.filters.developer = (e.target as HTMLInputElement).value.trim();
      this.update();
    });
    const num = (id: string) => {
      const v = $<HTMLInputElement>(id).value;
      return v === '' ? null : Number(v);
    };
    for (const id of ['f-mwmin', 'f-mwmax'])
      $<HTMLInputElement>(id).addEventListener('input', () => {
        this.filters.mwMin = num('f-mwmin');
        this.filters.mwMax = num('f-mwmax');
        this.update();
      });
    $<HTMLSelectElement>('f-cost').addEventListener('change', (e) => {
      this.filters.cost = (e.target as HTMLSelectElement).value as Filters['cost'];
      this.update();
    });
    $('f-reset').addEventListener('click', () => {
      const keepEst = this.filters.includeEstimates;
      this.filters = defaultFilters();
      this.filters.includeEstimates = keepEst;
      $<HTMLInputElement>('search').value = '';
      this.renderFilters();
      this.update();
    });
  }

  // ---------- stats bar ----------
  /** Census C30: one national figure for context. Hidden in a state view, and never added to project totals. */
  private contextChip(chip: (id: string, label: string, value: string, tip: string) => string): string {
    const c = this.data.manifest.context?.census_c30;
    if (this.state || !c?.value_musd_saar || !c.month) return '';
    const month = new Date(`${c.month}-15T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' });
    const src = c.source_id ? this.data.sources[c.source_id] : undefined;
    return chip(
      'c30',
      `US data center construction spending, yearly rate <span class="muted">(Census, ${month}${c.preliminary ? ', preliminary' : ''})</span>${
        src ? ` <a href="${esc(src.url)}" target="_blank" rel="noopener" class="small">source</a>` : ''
      }`,
      fmtUSD(c.value_musd_saar * 1e6),
      'National context only, from the US Census Bureau (Value of Construction Put in Place, private, seasonally adjusted annual rate). It covers all private data center construction, is not a sum of the projects here, and is never added to them. Filters do not change it.'
    );
  }

  private renderStats(s: ReturnType<typeof computeStats>) {
    const where = this.state ? this.map.stateName(this.state) ?? this.state : 'the US';
    const est = this.filters.includeEstimates;
    const total = s.costDisclosed + (est ? s.costEstimateAdded : 0);
    const coverage = `cost disclosed for ${fmtInt(s.costDisclosedCount)} of ${fmtInt(s.pipeline)} pipeline projects`;
    const estLine = est
      ? `<div class="stat-note warn">Includes ${fmtUSD(s.costEstimateAdded)} of third-party estimates for ${fmtInt(s.costEstimateCount)} projects</div>`
      : '';
    const filt = filtersActive(this.filters) ? ' Filters are applied.' : '';
    const big = (id: string, label: string, value: string, sub: string, tip: string, cls = '') => `
      <div class="stat ${cls}" tabindex="0" aria-describedby="tip-${id}">
        <div class="stat-value">${value}</div>
        <div class="stat-label">${label}</div>
        ${sub}
        <div class="stat-tip" role="tooltip" id="tip-${id}">${tip}${filt}</div>
      </div>`;
    const chip = (id: string, label: string, value: string, tip: string) => `
      <div class="chip" tabindex="0" aria-describedby="tip-${id}"><strong>${value}</strong> ${label}
        <div class="stat-tip" role="tooltip" id="tip-${id}">${tip}${filt}</div></div>`;

    $('stats').innerHTML = `
      <div class="stats-main">
        ${big(
          'cost',
          est ? 'Disclosed investment, incl. third-party estimates' : 'Disclosed investment',
          fmtUSD(total),
          `<div class="stat-note">${coverage}</div>${estLine}`,
          `Sum of costs announced by developers, companies or governments for planned and under-construction projects in ${esc(where)}. Nominal dollars, never adjusted; mixes whole-campus and single-phase figures (see each project's cost basis). ${coverage}.${
            est ? ' The toggle adds third-party estimates (e.g. Epoch AI) for projects with no disclosed cost; those are estimates, not disclosures.' : ''
          }`,
          'stat-money'
        )}
        ${big(
          'existing',
          'Existing',
          fmtInt(s.existing),
          '<div class="stat-key sw-operating"></div>',
          'Operating facilities mapped in open data (PNNL IM3 Atlas / OpenStreetMap) plus Epoch AI sites. Open data under-counts small and enterprise facilities, so this is a floor, not a census. Nearby buildings of the same operator are grouped as one campus.'
        )}
        ${big(
          'uc',
          'Under construction',
          fmtInt(s.underConstruction),
          '<div class="stat-key sw-under_construction"></div>',
          'Projects where physical construction has started, per a cited source.'
        )}
        ${big(
          'planned',
          'Planned',
          fmtInt(s.planned),
          '<div class="stat-key sw-planned"></div>',
          'Announced, proposed, filed or approved, but construction has not started. Coverage of the pipeline is being built state by state; see the methodology.'
        )}
      </div>
      <div class="stats-chips">
        ${chip(
          'mw',
          `MW where disclosed <span class="muted">(${fmtInt(s.mwCount)} of ${fmtInt(s.activeCount)} projects report MW)</span>`,
          fmtInt(s.mwTotal),
          `Sum of facility power, or IT capacity where that is all that is stated, over existing, under-construction and planned projects. ${fmtInt(s.mwCount)} of ${fmtInt(s.activeCount)} projects report MW. Some figures are third-party estimates (e.g. Epoch AI); each project's detail panel says what its figure is.`
        )}
        ${chip(
          'stopped',
          'stopped in last 12 months',
          fmtInt(s.stoppedLast12m),
          `Projects denied, withdrawn or cancelled with a decision date in the 12 months before ${esc(fmtDate(this.asOf.toISOString()))}. Excluded from the main counts.`
        )}
        ${chip(
          'risk',
          'High or Critical risk',
          fmtInt(s.highOrCritical),
          `Planned and under-construction projects with a High (50–74) or Critical (75–100) rule-based risk score. ${fmtInt(s.scoredPipeline)} of ${fmtInt(s.pipeline)} pipeline projects are scored. Not a probability.`
        )}
        ${this.contextChip(chip)}
        <label class="chip toggle"><input type="checkbox" id="est-toggle" ${est ? 'checked' : ''} /> Add third-party cost estimates</label>
      </div>`;
    $<HTMLInputElement>('est-toggle').addEventListener('change', (e) => {
      this.filters.includeEstimates = (e.target as HTMLInputElement).checked;
      this.update();
    });
  }

  // ---------- breadcrumb / state view ----------
  private renderBreadcrumb() {
    const opts = this.map
      .stateList()
      .map((s) => `<option value="${s.usps}" ${s.usps === this.state ? 'selected' : ''}>${esc(s.name)}</option>`)
      .join('');
    const name = this.state ? this.map.stateName(this.state) : null;
    $('breadcrumb').innerHTML = `
      <ol>
        <li>${this.state ? `<button type="button" class="link" id="bc-us">United States</button>` : '<span aria-current="page">United States</span>'}</li>
        ${name ? `<li aria-current="page">${esc(name)}</li>` : ''}
      </ol>
      ${this.state ? '<button type="button" class="btn btn-small" id="bc-back">← Back to US</button>' : ''}
      <label class="jump"><span class="visually-hidden">Go to state</span>
        <select id="bc-jump"><option value="">Go to state…</option>${opts}</select></label>
      <span class="zoom-btns"><button type="button" class="icon-btn" id="zoom-in" aria-label="Zoom in">+</button><button type="button" class="icon-btn" id="zoom-out" aria-label="Zoom out">−</button></span>
      ${this.map.unplaceableCount ? `<span class="muted small">${this.map.unplaceableCount} projects outside the map's projection are not drawn.</span>` : ''}`;
    $('bc-us')?.addEventListener('click', () => this.selectState(null));
    $('bc-back')?.addEventListener('click', () => this.selectState(null));
    $<HTMLSelectElement>('bc-jump').addEventListener('change', (e) => {
      const v = (e.target as HTMLSelectElement).value;
      this.selectState(v || null);
    });
    $('zoom-in').addEventListener('click', () => this.map.zoomBy(1.6));
    $('zoom-out').addEventListener('click', () => this.map.zoomBy(1 / 1.6));
  }

  selectState(usps: string | null, pushHash = true) {
    this.state = usps;
    this.map.zoomToState(usps);
    const panel = $('state-panel');
    panel.hidden = !usps;
    document.body.classList.toggle('state-view', !!usps);
    if (pushHash) {
      const h = usps ? `#state=${usps}` : '';
      if (location.hash !== h) history.replaceState(null, '', h || location.pathname + location.search);
    }
    if (usps) {
      loadCounties(this.data).then((topo) => {
        this.map.setCounties(topo);
        this.applyMoratoriumShading();
      });
    }
    this.update();
  }

  private moratoriumCounties(): Set<string> {
    const out = new Set<string>();
    for (const m of this.data.policies.local ?? []) {
      if (m.active && (m.policy_type === 'ban' || m.policy_type === 'moratorium') && m.county_fips) out.add(m.county_fips);
    }
    return out;
  }

  private applyMoratoriumShading() {
    this.map.setMoratoriumCounties(this.moratoriumCounties(), this.shadeMoratoria);
  }

  private renderStatePanel(list: Project[]) {
    const usps = this.state!;
    const name = this.map.stateName(usps) ?? usps;
    const summary = this.data.states[usps];
    const policy = summary?.policy ?? this.data.policies.state_policy?.states?.[usps] ?? null;
    const policyCard = !policy
      ? '<p class="muted">Not reviewed yet.</p>'
      : policy.actions.length
        ? `<div class="policy-head">${esc(policyLabel(policy.status))}</div>
          <details class="local-list"><summary>${policy.actions.length === 1 ? 'Details and source' : `All ${policy.actions.length} actions on record`}</summary><ul class="plain policy-list">${policy.actions.map((m) => this.policyItem(m)).join('')}</ul></details>
          <p class="hint">As of ${fmtDate(policy.as_of)}.</p>`
        : `<p class="muted">No statewide pause or tax-incentive change found as of ${fmtDate(policy.as_of)}.</p>`;
    const localHere = (this.data.policies.local ?? [])
      .filter((m) => m.state === usps)
      .sort((a, b) => Number(b.active !== false) - Number(a.active !== false) || (a.jurisdiction ?? '').localeCompare(b.jurisdiction ?? ''));
    const moratoria = summary?.active_local_moratoria ?? 0;

    const visible = list.filter((p) => p.status !== 'stopped' || this.filters.showStopped);
    const sorted = sortProjects(visible, this.sortKey, this.sortDir, displayName);
    const LIMIT = 400;
    const th = (k: SortKey, label: string, cls = '') => {
      const active = this.sortKey === k;
      const aria = active ? (this.sortDir === 1 ? 'ascending' : 'descending') : 'none';
      return `<th scope="col" class="${cls}" aria-sort="${aria}"><button type="button" class="sort" data-sort="${k}">${label}${active ? (this.sortDir === 1 ? ' ▲' : ' ▼') : ''}</button></th>`;
    };
    const rows = sorted
      .slice(0, LIMIT)
      .map((p) => {
        const tier = p.risk_tier
          ? `<span class="risk-tier tier-${p.risk_tier}">${TIER_LABEL[p.risk_tier]}${limitedData(p, this.limitedThreshold) ? ' (limited data)' : ''}</span>`
          : p.status === 'operating'
            ? '<span class="muted">n/a</span>'
            : p.status === 'stopped'
              ? '<span class="muted">outcome</span>'
              : '<span class="muted">—</span>';
        return `<tr>
          <td><button type="button" class="link row-open" data-id="${esc(p.id)}">${esc(displayName(p))}</button>
            <div class="muted small">${esc(p.municipality || p.county || '')}</div></td>
          <td><span class="swatch sw-${p.status}">${p.status === 'stopped' ? '✕' : ''}</span>${STATUS_LABEL[p.status]}</td>
          <td class="num">${projectMW(p) != null ? fmtInt(projectMW(p)) : '<span class="muted">—</span>'}</td>
          <td class="num">${p.cost_disclosed_usd != null ? fmtUSD(p.cost_disclosed_usd) : '<span class="muted">—</span>'}</td>
          <td>${tier}</td></tr>`;
      })
      .join('');

    $('state-panel').innerHTML = `
      <div class="panel-head">
        <h2>${esc(name)}</h2>
        <button type="button" class="btn btn-small" id="sp-back">← Back to US</button>
      </div>
      <section class="card">
        <h3>State policy</h3>${policyCard}
      </section>
      <section class="card card-row">
        <div><strong class="big">${fmtInt(moratoria)}</strong> active local ${moratoria === 1 ? 'moratorium or ban' : 'moratoria or bans'}</div>
        <label class="chk"><input type="checkbox" id="sp-shade" ${this.shadeMoratoria ? 'checked' : ''} /> Shade counties with an active ban or moratorium</label>
        ${localHere.length ? `<details class="local-list"><summary>List all ${fmtInt(localHere.length)} on record</summary><ul class="plain policy-list">${localHere.map((m) => this.policyItem(m)).join('')}</ul></details>` : ''}
        <p class="hint">Found so far in public sources; not a complete list. A shaded county may have a restriction in only one of its towns.</p>
      </section>
      <section class="card table-card">
        <h3>Projects <span class="muted small">(${fmtInt(visible.length)}${visible.length > LIMIT ? `, first ${LIMIT} shown` : ''})</span></h3>
        <div class="table-wrap">
          <table class="projects">
            <thead><tr>${th('name', 'Project')}${th('status', 'Status')}${th('mw', 'MW', 'num')}${th('cost', '$ disclosed', 'num')}${th('risk', 'Risk')}</tr></thead>
            <tbody>${rows || '<tr><td colspan="5" class="muted">No projects match the filters.</td></tr>'}</tbody>
          </table>
        </div>
      </section>`;
    $('sp-back').addEventListener('click', () => this.selectState(null));
    $<HTMLInputElement>('sp-shade').addEventListener('change', (e) => {
      this.shadeMoratoria = (e.target as HTMLInputElement).checked;
      this.applyMoratoriumShading();
    });
    $('state-panel')
      .querySelectorAll<HTMLButtonElement>('button[data-sort]')
      .forEach((b) =>
        b.addEventListener('click', () => {
          const k = b.dataset.sort as SortKey;
          if (this.sortKey === k) this.sortDir = this.sortDir === 1 ? -1 : 1;
          else {
            this.sortKey = k;
            this.sortDir = k === 'name' || k === 'status' || k === 'municipality' ? 1 : -1;
          }
          this.renderStatePanel(this.statsSet());
          ($('state-panel').querySelector(`button[data-sort="${k}"]`) as HTMLButtonElement | null)?.focus();
        })
      );
    $('state-panel')
      .querySelectorAll<HTMLButtonElement>('button.row-open')
      .forEach((b) =>
        b.addEventListener('click', () => {
          const p = this.data.projects.find((x) => x.id === b.dataset.id);
          if (p) this.openDetail(p);
        })
      );
  }

  private policyItem(m: PolicyAction): string {
    const when = policyWhen(m);
    const links = m.source_ids
      .map((sid) => this.data.sources[sid])
      .filter(Boolean)
      .map((x) => `<a href="${esc(x.url)}" target="_blank" rel="noopener" title="${esc(x.title)}">${esc(x.publisher)}${x.pub_date ? `, ${fmtDateP(x.pub_date, x.pub_date_precision)}` : ''}</a>`);
    return `<li class="${m.active === false ? 'inactive' : ''}"><strong>${m.jurisdiction ? `${esc(m.jurisdiction)}: ${esc(policyLabel(m.policy_type).toLowerCase())}` : esc(policyLabel(m.policy_type))}</strong>${
      m.scope ? `<div>${esc(m.scope)}</div>` : ''
    }${when ? `<div class="hint">${esc(when)}</div>` : ''}<div class="small">${[...new Set(links)].join(' · ')}</div></li>`;
  }

  // ---------- tooltip ----------
  private showTooltip(members: Project[] | null, x: number, y: number) {
    const tip = $('tooltip');
    if (!members) {
      tip.hidden = true;
      return;
    }
    const p = members[0];
    if (members.length > 1) {
      tip.innerHTML = `<div class="tt-name">${members.length} projects at this point</div>
        <div class="tt-place">${esc(sharedPlace(members))}${members.every((m) => m.location_approximate) ? ' · approximate location' : ''}</div>
        <div>${esc(statusCounts(members))}</div><div class="muted">Click to list them</div>`;
      this.placeTooltip(tip, x, y);
      return;
    }
    const cost =
      p.cost_disclosed_usd != null
        ? fmtUSD(p.cost_disclosed_usd)
        : p.cost_estimate_usd != null
          ? `Not disclosed <span class="muted">(est. ${fmtUSD(p.cost_estimate_usd)}${p.cost_estimate_by ? `, ${esc(p.cost_estimate_by)}` : ''})</span>`
          : 'Not disclosed';
    let risk: string;
    if (p.status === 'operating') risk = 'n/a';
    else if (p.status === 'stopped') risk = esc(p.status_detail || 'Stopped');
    else if (!p.risk_tier) risk = '<span class="muted">not yet scored</span>';
    else {
      const reasons = [...(p.risk_components ?? [])]
        .filter((c) => c.points > 0)
        .sort((a, b) => b.points - a.points)
        .slice(0, 3)
        .map((c) => `<li>${esc(factorLabel(c.factor))} (+${c.points})</li>`)
        .join('');
      risk = `<span class="risk-tier tier-${p.risk_tier}">${TIER_LABEL[p.risk_tier]}${limitedData(p, this.limitedThreshold) ? ' (limited data)' : ''}</span>${
        reasons && hasRiskRing(p) ? `<ul class="reasons">${reasons}</ul>` : ''
      }`;
    }
    tip.innerHTML = `<div class="tt-name">${esc(displayName(p))}</div>
      <div class="tt-place">${esc(placeLine(p))}${p.location_approximate ? ' · approximate location' : ''}</div>
      <dl>
        <div><dt>Status</dt><dd><span class="swatch sw-${p.status}">${p.status === 'stopped' ? '✕' : ''}</span>${STATUS_LABEL[p.status]}</dd></div>
        <div><dt>Cost</dt><dd>${cost}</dd></div>
        <div><dt>MW</dt><dd>${projectMW(p) != null ? fmtMW(projectMW(p)) : 'Not disclosed'}</dd></div>
        <div><dt>Risk</dt><dd>${risk}</dd></div>
      </dl>
      ${p.possible_stop ? '<div class="badge badge-alert">Possible stop: unverified</div>' : ''}`;
    this.placeTooltip(tip, x, y);
  }

  private placeTooltip(tip: HTMLElement, x: number, y: number) {
    tip.hidden = false;
    const wrap = $('map-region').getBoundingClientRect();
    const tw = tip.offsetWidth;
    const thh = tip.offsetHeight;
    let left = x - wrap.left + 14;
    let top = y - wrap.top + 14;
    if (left + tw > wrap.width - 8) left = x - wrap.left - tw - 14;
    if (top + thh > wrap.height - 8) top = y - wrap.top - thh - 14;
    tip.style.left = `${Math.max(4, left)}px`;
    tip.style.top = `${Math.max(4, top)}px`;
  }

  // ---------- detail panel ----------
  openDetail(p: Project) {
    this.selected = p;
    this.lastFocus = document.activeElement as HTMLElement | null;
    const el = $('detail');
    el.innerHTML = renderDetail(p, this.data, this.limitedThreshold);
    el.hidden = false;
    el.scrollTop = 0;
    document.body.classList.add('detail-open');
    this.map.setSelectedProject(p);
    el.querySelector<HTMLButtonElement>('[data-close-detail]')?.addEventListener('click', () => this.closeDetail());
    el.querySelector<HTMLElement>('h2')?.setAttribute('tabindex', '-1');
    el.querySelector<HTMLElement>('h2')?.focus();
  }

  closeDetail() {
    $('detail').hidden = true;
    document.body.classList.remove('detail-open');
    this.selected = null;
    this.map.setSelectedProject(null);
    this.lastFocus?.focus?.();
  }

  // ---------- modals ----------
  /** Records that share one map point: list them so each can be opened. */
  private openStack(members: Project[]) {
    $('tooltip').hidden = true;
    const approx = members.every((m) => m.location_approximate);
    const rows = members
      .map(
        (p) => `<li><span class="swatch sw-${p.status}">${p.status === 'stopped' ? '✕' : ''}</span>
          <button type="button" class="link" data-open="${esc(p.id)}">${esc(displayName(p))}</button>
          <span class="muted small">${esc(
            [STATUS_LABEL[p.status], p.developer || p.operator || p.owner, p.cost_disclosed_usd != null ? fmtUSD(p.cost_disclosed_usd) : null, projectMW(p) != null ? fmtMW(projectMW(p)) : null]
              .filter(Boolean)
              .join(' · ')
          )}</span></li>`
      )
      .join('');
    this.openModal(`
      <div class="modal-head"><h2 id="modal-title" tabindex="-1">${members.length} projects at this point</h2>
        <button type="button" class="icon-btn" data-close-modal aria-label="Close">✕</button></div>
      <p class="hint">${esc(sharedPlace(members))}. ${
        approx
          ? 'Their sources name only a town or county, so these projects share one approximate point. It does not mark their actual sites.'
          : 'These records have the same coordinates.'
      }</p>
      <ul class="plain stack-list">${rows}</ul>`);
    this.bindOpenLinks($('modal'));
  }

  private openModal(html: string) {
    this.lastFocus = document.activeElement as HTMLElement | null;
    const m = $('modal');
    m.innerHTML = html;
    m.hidden = false;
    $('modal-backdrop').hidden = false;
    m.querySelector<HTMLButtonElement>('[data-close-modal]')?.addEventListener('click', () => this.closeModal());
    m.querySelector<HTMLElement>('h2')?.focus();
  }
  private closeModal() {
    $('modal').hidden = true;
    $('modal-backdrop').hidden = true;
    this.lastFocus?.focus?.();
  }

  private openChanges(days: 7 | 30) {
    const cutoff = new Date(this.asOf.getTime() - days * 864e5);
    const byId = new Map(this.data.projects.map((p) => [p.id, p]));
    const pols = new Map(
      [...(this.data.policies.local ?? []), ...Object.values(this.data.policies.state_policy?.states ?? {}).flatMap((x) => x?.actions ?? [])].map((m) => [m.id, m])
    );
    const policyName = (id: string) => {
      const m = pols.get(id);
      return m ? `${m.jurisdiction ?? this.map.stateName(m.state) ?? m.state}${m.jurisdiction ? `, ${m.state}` : ''}: ${policyLabel(m.policy_type).toLowerCase()}` : id;
    };
    const list = this.data.changes
      .filter((c) => {
        const d = parseDate(c.date);
        return d && d >= cutoff;
      })
      .sort((a, b) => (a.date < b.date ? 1 : -1));
    const rows = list
      .slice(0, 500)
      .map((c) => {
        const p = byId.get(c.project_id);
        const src = c.source_id ? this.data.sources[c.source_id] : null;
        const v = (x: unknown) => (x == null || x === '' ? '—' : typeof x === 'object' ? JSON.stringify(x) : String(x));
        return `<li><span class="tl-date">${fmtDate(c.date)}</span>
          ${p ? `<button type="button" class="link" data-open="${esc(p.id)}">${esc(displayName(p))}</button>` : c.new === 'removed' ? esc(v(c.old ?? c.project_id)) : esc(policyName(c.project_id))}
          — ${c.field === '(record)' ? `record ${esc(v(c.new))}` : `${esc(humanize(c.field))}: ${c.old == null ? '' : `${esc(v(c.old))} → `}${esc(v(c.new))}`}
          ${src ? ` <a href="${esc(src.url)}" target="_blank" rel="noopener" class="small">source</a>` : ''}
          <span class="muted small">(${c.correction ? 'correction of our earlier reading' : esc(humanize(c.applied_by))})</span></li>`;
      })
      .join('');
    this.openModal(`
      <div class="modal-head"><h2 id="modal-title" tabindex="-1">What changed</h2>
        <button type="button" class="icon-btn" data-close-modal aria-label="Close">✕</button></div>
      <div class="seg" role="group" aria-label="Period">
        <button type="button" class="btn btn-small ${days === 7 ? 'active' : ''}" data-days="7" aria-pressed="${days === 7}">Last 7 days</button>
        <button type="button" class="btn btn-small ${days === 30 ? 'active' : ''}" data-days="30" aria-pressed="${days === 30}">Last 30 days</button>
      </div>
      <p class="hint">Verified changes from the change log, newest first. ${fmtInt(list.length)} in the last ${days} days.</p>
      ${rows ? `<ol class="timeline">${rows}</ol>` : `<p class="muted">No changes recorded in the last ${days} days.</p>`}`);
    const m = $('modal');
    m.querySelectorAll<HTMLButtonElement>('button[data-days]').forEach((b) =>
      b.addEventListener('click', () => this.openChanges(Number(b.dataset.days) as 7 | 30))
    );
    this.bindOpenLinks(m);
  }

  private openSignals(only: 'all' | 'tracked' = 'all') {
    const here = this.data.signals.filter((s) => !this.state || s.state === this.state);
    const list = here
      .filter((s) => only === 'all' || s.matched_project_ids.length > 0)
      .sort((a, b) => (a.date < b.date ? 1 : -1))
      .slice(0, 300);
    const where = this.state ? ` in ${esc(this.map.stateName(this.state) ?? this.state)}` : '';
    const nameOf = (id: string) => {
      const p = this.data.projects.find((x) => x.id === id);
      return p ? displayName(p) : null;
    };
    const seg = (k: 'all' | 'tracked', label: string) =>
      `<button type="button" class="btn btn-small ${only === k ? 'active' : ''}" data-only="${k}" aria-pressed="${only === k}">${label}</button>`;
    this.openModal(`
      <div class="modal-head"><h2 id="modal-title" tabindex="-1">Latest signals <span class="tag tag-unverified">unverified</span></h2>
        <button type="button" class="icon-btn" data-close-modal aria-label="Close">✕</button></div>
      <div class="seg" role="group" aria-label="Which signals">${seg('all', 'All')}${seg('tracked', 'On tracked projects')}</div>
      <p class="hint">${fmtInt(list.length)} headlines and government-page hits${where} from the daily scan, newest first. They are leads, not facts: they change no fields and add no risk points until a research run verifies them against the source documents. News discovery: <a href="https://www.gdeltproject.org/" target="_blank" rel="noopener">GDELT Project</a>.</p>
      ${
        list.length
          ? `<ul class="plain">${list.map((s) => signalItem(s, undefined, nameOf)).join('')}</ul>`
          : `<p class="muted">${this.data.signals.length ? `None${where} right now.` : 'No signals yet. They appear here once the daily news and government-page scan runs.'}</p>`
      }`);
    const m = $('modal');
    m.querySelectorAll<HTMLButtonElement>('button[data-only]').forEach((b) =>
      b.addEventListener('click', () => this.openSignals(b.dataset.only as 'all' | 'tracked'))
    );
    this.bindOpenLinks(m);
  }

  private bindOpenLinks(root: HTMLElement) {
    root.querySelectorAll<HTMLButtonElement>('button[data-open]').forEach((b) =>
      b.addEventListener('click', () => {
        const p = this.data.projects.find((x) => x.id === b.dataset.open);
        if (p) {
          this.closeModal();
          this.openDetail(p);
        }
      })
    );
  }

  // ---------- legend / footer ----------
  private renderLegend() {
    // Folded on phones, where it would cover most of the map.
    $('legend').innerHTML = `
      <details ${window.matchMedia('(max-width: 860px)').matches ? '' : 'open'}><summary class="legend-title">Legend</summary>
      <ul>
        <li><span class="lg-dot sw-operating"></span>Existing</li>
        <li><span class="lg-dot sw-under_construction"></span>Under construction</li>
        <li><span class="lg-dot sw-planned"></span>Planned</li>
        <li><span class="lg-x">✕</span>Stopped</li>
        <li><span class="lg-dot hollow"></span>Approximate location</li>
        <li><span class="lg-count">3</span>Several projects at one point</li>
        <li><span class="lg-size"><i></i><i></i><i></i></span>Size = MW (fixed when unknown)</li>
        <li class="lg-risk"><span class="lg-ring r1"></span><span class="lg-ring r2"></span><span class="lg-ring r3"></span>Risk: Elevated · High · Critical</li>
        <li><span class="lg-alert">!</span>News alert (unverified)</li>
      </ul></details>`;
  }

  private renderFooter() {
    const attr = this.data.manifest.attribution ?? [];
    const items = attr.map((a) => (a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.text)}</a>` : esc(a.text)));
    $('footer').innerHTML = `
      <p class="attr">${items.join(' · ') || 'Contains information from OpenStreetMap and the PNNL IM3 Open Source Data Center Atlas, available under the ODbL.'}</p>
      <p class="small muted">Published data: <a href="https://github.com/liamk1101/us-data-center-tracker/blob/main/DATA_LICENSE" target="_blank" rel="noopener">ODbL</a>.
        Facts are paraphrased with links to their sources; unknown values show as "Not disclosed".
        <a href="https://github.com/liamk1101/us-data-center-tracker/blob/main/docs/METHODOLOGY.md" target="_blank" rel="noopener">Methodology</a> ·
        <a href="https://github.com/liamk1101/us-data-center-tracker/blob/main/docs/SOURCES.md" target="_blank" rel="noopener">Sources</a> ·
        <a href="https://github.com/liamk1101/us-data-center-tracker/issues/new" target="_blank" rel="noopener">Report an issue</a></p>`;
  }
}

new App().start().catch((e) => console.error(e));
