// US map: SVG state/county boundaries under a canvas of project dots. d3-geo geoAlbersUsa + d3-zoom.
import { geoAlbersUsa, geoContains, geoPath, type GeoPermissibleObjects } from 'd3-geo';
import { quadtree, type Quadtree } from 'd3-quadtree';
import { select, type Selection } from 'd3-selection';
import 'd3-transition';
import { zoom, zoomIdentity, type ZoomBehavior, type ZoomTransform } from 'd3-zoom';
import { feature, mesh } from 'topojson-client';
import type { Feature, FeatureCollection, Geometry } from 'geojson';
import type { Topology, GeometryCollection } from 'topojson-specification';
import { cssVar, projectMW, statusColor } from './format';
import { hasRiskRing } from './model';
import type { Project } from './types';

type StateProps = { name: string; usps: string; fips: string };
type CountyProps = { name: string; state: string; fips: string };
type StateFeature = Feature<Geometry, StateProps>;
type CountyFeature = Feature<Geometry, CountyProps>;

interface Placed {
  p: Project;
  x: number; // base (k=1) projected coordinates
  y: number;
}

/** One marker: a single record, or several records whose coordinates are identical (usually because their
 *  sources name only a town or county). Those are never spread out: that would draw places no source gives. */
interface Marker extends Placed {
  members: Project[]; // all records at the point, pipeline first; members[0] === p
}

export interface MapCallbacks {
  onStateClick(usps: string): void;
  onBackgroundClick(): void;
  onProjectClick(p: Project): void;
  /** Several records share the clicked point. */
  onStackClick(members: Project[]): void;
  onHover(members: Project[] | null, clientX: number, clientY: number): void;
}

const RING_WIDTH: Record<string, number> = { elevated: 1.25, high: 2.4, critical: 3.8 };

export class TrackerMap {
  private el: HTMLElement;
  private svg: Selection<SVGSVGElement, unknown, null, undefined>;
  private gRoot: Selection<SVGGElement, unknown, null, undefined>;
  private gStates: Selection<SVGGElement, unknown, null, undefined>;
  private gCounties: Selection<SVGGElement, unknown, null, undefined>;
  private gBorders: Selection<SVGGElement, unknown, null, undefined>;
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private zoomer: ZoomBehavior<HTMLElement, unknown>;
  private t: ZoomTransform = zoomIdentity;
  private width = 0;
  private height = 0;
  private projection = geoAlbersUsa();
  private path = geoPath(this.projection);
  private states: StateFeature[] = [];
  private statesFC: FeatureCollection<Geometry, StateProps>;
  private topo: Topology;
  private counties: CountyFeature[] | null = null;
  private all: Project[] = [];
  private placed: Placed[] = [];
  private visible: Placed[] = [];
  private markers: Marker[] = [];
  private tree: Quadtree<Marker> | null = null;
  private hovered: Marker | null = null;
  private selected: Project | null = null;
  private selectedState: string | null = null;
  private moratoriumCounties = new Set<string>();
  private shadeMoratoria = false;
  private raf = 0;
  private unplaceable = 0;

  constructor(el: HTMLElement, topo: unknown, private cb: MapCallbacks) {
    this.el = el;
    this.topo = topo as Topology;
    const obj = this.topo.objects.states as GeometryCollection<StateProps>;
    this.statesFC = feature(this.topo, obj) as unknown as FeatureCollection<Geometry, StateProps>;
    this.states = this.statesFC.features;

    this.svg = select(el).append('svg').attr('class', 'map-svg').attr('aria-hidden', 'true');
    this.gRoot = this.svg.append('g');
    this.gStates = this.gRoot.append('g').attr('class', 'states');
    this.gCounties = this.gRoot.append('g').attr('class', 'counties');
    this.gBorders = this.gRoot.append('g').attr('class', 'borders');
    this.canvas = document.createElement('canvas');
    this.canvas.className = 'map-canvas';
    el.appendChild(this.canvas);
    this.ctx = this.canvas.getContext('2d')!;

    this.zoomer = zoom<HTMLElement, unknown>()
      .scaleExtent([1, 60])
      .on('zoom', (e) => {
        this.t = e.transform;
        this.gRoot.attr('transform', this.t.toString());
        this.gRoot.style('--k', String(this.t.k));
        // dots move under a still cursor: drop the hover so a stale tooltip never names the wrong dot
        if (this.hovered) {
          this.hovered = null;
          this.cb.onHover(null, 0, 0);
        }
        this.requestDraw();
      });
    select(el).call(this.zoomer).on('dblclick.zoom', null);

    el.addEventListener('mousemove', (e) => this.handleMove(e));
    el.addEventListener('mouseleave', () => {
      this.hovered = null;
      this.cb.onHover(null, 0, 0);
      this.requestDraw();
    });
    el.addEventListener('click', (e) => this.handleClick(e));

    new ResizeObserver(() => this.resize()).observe(el);
    this.resize();
  }

  get unplaceableCount() {
    return this.unplaceable;
  }

  setProjects(all: Project[]) {
    this.all = all;
    this.place();
  }

  setVisible(list: Project[]) {
    const ids = new Set(list.map((p) => p.id));
    // draw order: stopped, existing, then pipeline on top
    const rank = (p: Project) => (p.status === 'stopped' ? 0 : p.status === 'operating' ? 1 : 2);
    this.visible = this.placed.filter((d) => ids.has(d.p.id)).sort((a, b) => rank(a.p) - rank(b.p));
    const byPoint = new Map<string, Placed[]>();
    for (const d of this.visible) {
      const key = `${d.p.lat.toFixed(5)},${d.p.lon.toFixed(5)}`;
      const g = byPoint.get(key);
      if (g) g.push(d);
      else byPoint.set(key, [d]);
    }
    this.markers = [...byPoint.values()]
      .map((g) => {
        const top = [...g].sort((a, b) => rank(b.p) - rank(a.p));
        return { ...top[0], members: top.map((d) => d.p) };
      })
      .sort((a, b) => Number(a.members.length > 1) - Number(b.members.length > 1) || rank(a.p) - rank(b.p));
    this.hovered = null;
    this.tree = quadtree<Marker>()
      .x((d) => d.x)
      .y((d) => d.y)
      .addAll(this.markers);
    this.requestDraw();
  }

  /** Page coordinates of a record's marker (used by the UI tests). */
  screenPoint(id: string): { x: number; y: number; count: number } | null {
    const d = this.markers.find((m) => m.members.some((p) => p.id === id));
    if (!d) return null;
    const r = this.el.getBoundingClientRect();
    return { x: r.left + this.t.applyX(d.x), y: r.top + this.t.applyY(d.y), count: d.members.length };
  }

  setSelectedProject(p: Project | null) {
    this.selected = p;
    this.requestDraw();
  }

  setMoratoriumCounties(fips: Set<string>, shade: boolean) {
    this.moratoriumCounties = fips;
    this.shadeMoratoria = shade;
    this.renderCounties();
  }

  setCounties(topo: unknown | null) {
    if (!topo) return;
    const t = topo as Topology;
    const obj = t.objects.counties as GeometryCollection<CountyProps>;
    this.counties = (feature(t, obj) as unknown as FeatureCollection<Geometry, CountyProps>).features;
    this.renderCounties();
  }

  stateName(usps: string): string | null {
    return this.states.find((s) => s.properties.usps === usps)?.properties.name ?? null;
  }
  stateList(): { usps: string; name: string; fips: string }[] {
    return this.states
      .map((s) => ({ usps: s.properties.usps, name: s.properties.name, fips: s.properties.fips }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  /** Which state polygon contains a lon/lat (for data QA in the UI; returns USPS or null). */
  stateAt(lon: number, lat: number): string | null {
    const f = this.states.find((s) => geoContains(s as GeoPermissibleObjects, [lon, lat]));
    return f ? f.properties.usps : null;
  }

  zoomToState(usps: string | null, animate = true) {
    this.selectedState = usps;
    this.gStates.selectAll<SVGPathElement, StateFeature>('path').classed('dim', (d) => !!usps && d.properties.usps !== usps);
    this.gStates.selectAll<SVGPathElement, StateFeature>('path').classed('selected', (d) => d.properties.usps === usps);
    this.renderCounties();
    let target = zoomIdentity;
    if (usps) {
      const f = this.states.find((s) => s.properties.usps === usps);
      if (f) {
        const [[x0, y0], [x1, y1]] = this.path.bounds(f);
        const dx = Math.max(x1 - x0, 1);
        const dy = Math.max(y1 - y0, 1);
        // Keep the state clear of the legend in the bottom-left corner.
        const legend = document.getElementById('legend');
        const legendW = legend && legend.offsetParent ? legend.offsetWidth + 16 : 0;
        const inset = this.width - legendW >= 360 ? legendW : 0;
        const availW = this.width - inset;
        const k = Math.min(40, 0.86 / Math.max(dx / availW, dy / this.height));
        const cx = (x0 + x1) / 2;
        const cy = (y0 + y1) / 2;
        target = zoomIdentity.translate(inset + availW / 2 - k * cx, this.height / 2 - k * cy).scale(k);
      }
    }
    const sel = select(this.el);
    if (animate && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      sel.transition().duration(750).call(this.zoomer.transform, target);
    } else {
      sel.call(this.zoomer.transform, target);
    }
  }

  zoomBy(factor: number) {
    select(this.el).transition().duration(250).call(this.zoomer.scaleBy, factor);
  }

  private resize() {
    const r = this.el.getBoundingClientRect();
    const w = Math.max(320, Math.round(r.width));
    const h = Math.max(240, Math.round(r.height));
    if (w === this.width && h === this.height) return;
    this.width = w;
    this.height = h;
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = w * dpr;
    this.canvas.height = h * dpr;
    this.canvas.style.width = `${w}px`;
    this.canvas.style.height = `${h}px`;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.svg.attr('width', w).attr('height', h).attr('viewBox', `0 0 ${w} ${h}`);
    this.projection.fitExtent(
      [
        [12, 12],
        [w - 12, h - 12],
      ],
      this.statesFC
    );
    this.path = geoPath(this.projection);
    this.zoomer.extent([
      [0, 0],
      [w, h],
    ]);
    this.zoomer.translateExtent([
      [-w * 0.25, -h * 0.25],
      [w * 1.25, h * 1.25],
    ]);
    this.renderStates();
    this.renderCounties();
    this.place();
    if (this.selectedState) this.zoomToState(this.selectedState, false);
  }

  private renderStates() {
    this.gStates
      .selectAll<SVGPathElement, StateFeature>('path')
      .data(this.states, (d) => d.properties.fips)
      .join('path')
      .attr('d', (d) => this.path(d) ?? '')
      .attr('data-usps', (d) => d.properties.usps)
      .classed('state', true);
    const borders = mesh(this.topo, this.topo.objects.states as GeometryCollection, (a, b) => a !== b);
    this.gBorders.selectAll('path').data([borders]).join('path').attr('class', 'state-borders').attr('d', this.path(borders) ?? '');
  }

  private renderCounties() {
    if (!this.counties || !this.selectedState) {
      this.gCounties.selectAll('path').remove();
      return;
    }
    const st = this.states.find((s) => s.properties.usps === this.selectedState);
    if (!st) return;
    const fips = st.properties.fips;
    const list = this.counties.filter((c) => c.properties.state === fips);
    this.gCounties
      .selectAll<SVGPathElement, CountyFeature>('path')
      .data(list, (d) => d.properties.fips)
      .join('path')
      .attr('class', 'county')
      .classed('moratorium', (d) => this.shadeMoratoria && this.moratoriumCounties.has(d.properties.fips))
      .attr('d', (d) => this.path(d) ?? '')
      .append('title')
      .text((d) => d.properties.name);
  }

  private place() {
    if (!this.width) return;
    this.unplaceable = 0;
    const out: Placed[] = [];
    for (const p of this.all) {
      const xy = this.projection([p.lon, p.lat]);
      if (!xy) {
        this.unplaceable++;
        continue;
      }
      out.push({ p, x: xy[0], y: xy[1] });
    }
    this.placed = out;
    if (this.visible.length) this.setVisible(this.visible.map((d) => d.p));
  }

  private zoomFactor() {
    return Math.min(2.6, 1 + 0.32 * Math.log2(this.t.k));
  }

  radius(p: Project): number {
    const mw = projectMW(p);
    const base = mw == null ? 3 : Math.min(11, 3.2 + 1.6 * Math.sqrt(Math.max(mw, 0) / 50));
    return base * this.zoomFactor();
  }

  /** Smallest radius that fits the count on a numbered marker. */
  private countRadius(d: Marker): number {
    return (d.members.length > 9 ? 8 : 7) * Math.min(1.6, this.zoomFactor());
  }

  /** A numbered marker is at least as large as its largest record, so size still shows MW. */
  private markerRadius(d: Marker): number {
    if (d.members.length === 1) return this.radius(d.p);
    return Math.max(this.countRadius(d), ...d.members.map((p) => this.radius(p)));
  }

  /** A numbered marker: the count of records at one point, in the color of their status if they share one. */
  private drawStack(d: Marker, x: number, y: number) {
    const ctx = this.ctx;
    const r = this.markerRadius(d);
    const same = d.members.every((p) => p.status === d.p.status);
    const color = same ? statusColor(d.p.status) : cssVar('--ink-2', '#4a5566');
    const approx = d.members.some((p) => p.location_approximate);
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = approx ? '#ffffff' : color;
    ctx.fill();
    ctx.strokeStyle = approx ? color : '#ffffff';
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.fillStyle = approx ? color : '#ffffff';
    ctx.font = `700 ${Math.round(this.countRadius(d) * 1.25)}px ${cssVar('--font', 'sans-serif')}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(d.members.length), x, y + 0.5);
  }

  private requestDraw() {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => {
      this.raf = 0;
      this.draw();
    });
  }

  private draw() {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.width, this.height);
    const t = this.t;
    const red = cssVar('--c-risk', '#c81e1e');
    const stopped = cssVar('--c-stopped', '#8a929c');
    const alert = cssVar('--accent', '#364D6E');
    const zf = this.zoomFactor();
    const pad = 20;
    // pass 1: dots, stopped markers and numbered markers
    for (const d of this.markers) {
      const x = t.applyX(d.x);
      const y = t.applyY(d.y);
      if (x < -pad || y < -pad || x > this.width + pad || y > this.height + pad) continue;
      if (d.members.length > 1) {
        this.drawStack(d, x, y);
        continue;
      }
      const p = d.p;
      if (p.status === 'stopped') {
        const s = 3.2 * zf;
        ctx.strokeStyle = stopped;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(x - s, y - s);
        ctx.lineTo(x + s, y + s);
        ctx.moveTo(x + s, y - s);
        ctx.lineTo(x - s, y + s);
        ctx.stroke();
        continue;
      }
      const r = this.radius(p);
      const color = statusColor(p.status);
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      if (p.location_approximate) {
        ctx.fillStyle = 'rgba(255,255,255,0.85)';
        ctx.fill();
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.6;
        ctx.stroke();
      } else {
        ctx.fillStyle = color;
        ctx.globalAlpha = p.status === 'operating' ? 0.78 : 0.95;
        ctx.fill();
        ctx.globalAlpha = 1;
        ctx.strokeStyle = 'rgba(255,255,255,0.9)';
        ctx.lineWidth = 0.6;
        ctx.stroke();
      }
    }
    // pass 2: risk rings and news-alert badges (on top)
    const tierRank = ['elevated', 'high', 'critical'];
    for (const d of this.markers) {
      // A numbered marker carries the highest risk tier, and any alert, among its records.
      const p = d.members
        .filter((m) => hasRiskRing(m))
        .sort((a, b) => tierRank.indexOf(b.risk_tier!) - tierRank.indexOf(a.risk_tier!))[0] ?? d.p;
      const ring = hasRiskRing(p);
      const alerted = d.members.some((m) => m.status !== 'stopped' && ((m.signals?.length ?? 0) > 0 || !!m.possible_stop));
      if (!ring && !alerted) continue;
      const x = t.applyX(d.x);
      const y = t.applyY(d.y);
      if (x < -pad || y < -pad || x > this.width + pad || y > this.height + pad) continue;
      const r = this.markerRadius(d);
      if (ring) {
        const w = RING_WIDTH[p.risk_tier!] ?? 1.25;
        ctx.strokeStyle = red;
        ctx.lineWidth = w;
        ctx.beginPath();
        ctx.arc(x, y, r + 1.5 + w / 2, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (alerted) {
        const bx = x + r + 3;
        const by = y - r - 3;
        ctx.fillStyle = alert;
        ctx.beginPath();
        ctx.arc(bx, by, 3, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#fff';
        ctx.fillRect(bx - 0.6, by - 1.9, 1.2, 2.2);
        ctx.fillRect(bx - 0.6, by + 0.9, 1.2, 1);
      }
    }
    // highlight
    const sel = this.selected;
    const selected = sel ? (this.markers.find((m) => m.members.includes(sel)) ?? null) : null;
    for (const d of [selected, this.hovered]) {
      if (!d) continue;
      const x = t.applyX(d.x);
      const y = t.applyY(d.y);
      const r = this.markerRadius(d) + (d.members.some((m) => hasRiskRing(m)) ? 6 : 3);
      ctx.strokeStyle = '#111827';
      ctx.lineWidth = d === selected ? 2 : 1.25;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  private findAt(clientX: number, clientY: number): Marker | null {
    if (!this.tree) return null;
    const r = this.el.getBoundingClientRect();
    const [bx, by] = this.t.invert([clientX - r.left, clientY - r.top]);
    const radius = (12 * this.zoomFactor()) / this.t.k;
    return this.tree.find(bx, by, radius) ?? null;
  }

  private handleMove(e: MouseEvent) {
    const d = this.findAt(e.clientX, e.clientY);
    if (d !== this.hovered) {
      this.hovered = d;
      this.requestDraw();
    }
    this.el.style.cursor = d ? 'pointer' : 'grab';
    this.cb.onHover(d ? d.members : null, e.clientX, e.clientY);
  }

  private handleClick(e: MouseEvent) {
    if (e.defaultPrevented) return;
    const d = this.findAt(e.clientX, e.clientY);
    if (d) {
      if (d.members.length > 1) this.cb.onStackClick(d.members);
      else this.cb.onProjectClick(d.p);
      return;
    }
    const r = this.el.getBoundingClientRect();
    const [bx, by] = this.t.invert([e.clientX - r.left, e.clientY - r.top]);
    const ll = this.projection.invert?.([bx, by]);
    const usps = ll ? this.stateAt(ll[0], ll[1]) : null;
    if (usps) this.cb.onStateClick(usps);
    else this.cb.onBackgroundClick();
  }
}
