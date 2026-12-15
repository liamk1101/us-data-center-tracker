"""Cluster dataset features into project/campus records (brief section 3).

Rules (documented in docs/METHODOLOGY.md):
- PNNL Atlas and OSM rows for the same OSM element (same id, compatible geometry, < 300 m) merge.
- Features with the same status merge when:
    * one is a campus area and the other lies within it (radius from the campus area, + 100 m), or
    * they share an operator (fuzzy match >= 85) and are within 1 km, or
    * neither operator conflicts and they are within 75 m (adjoining buildings).
  Groups whose operators conflict never merge.
- An Epoch AI site joins the nearby group whose operator/owner/name matches its owner or name, or the
  only group within 300 m when its location is street-precise. Two Epoch sites never merge.
- State and county come from Census boundaries at the chosen point.
Ids stay stable through data/master/id_registry.json. Merging two existing ids is never automatic:
the records are kept apart and flagged for human review.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from rapidfuzz import fuzz

from tracker import geo
from tracker.ingest.common import Feature
from tracker.models import Conflict, ConflictValue, Project
from tracker.store import stable_id

R_SAME_ELEMENT = 300.0
R_SAME_OPERATOR = 1000.0
R_ADJOIN = 75.0
CAMPUS_PAD = 100.0
EPOCH_R_STREET = 2000.0
EPOCH_R_APPROX = 8000.0
EPOCH_R_NEAREST = 300.0
MAX_CAMPUS_DIAG = 3000.0     # a campus never spans more than 3 km corner to corner (stops chaining)

_SUFFIX = re.compile(r"\b(inc|llc|l\.l\.c|corp|corporation|co|company|ltd|lp|holdings|group|data ?cent(er|re)s?|services?)\b\.?", re.I)


def norm_org(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"[^a-z0-9 ]+", " ", _SUFFIX.sub(" ", s.lower()))
    return " ".join(s.split())


def orgs_match(a: str, b: str, threshold: int = 85) -> bool:
    return bool(a) and bool(b) and fuzz.token_set_ratio(a, b) >= threshold


def dist_m(a: Feature, b: Feature) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _num_id(key: str) -> tuple[str, str]:
    ds, rest = key.split(":", 1)
    typ, _, num = rest.partition("/")
    return typ, num


def same_element(a: Feature, b: Feature) -> bool:
    if {a.dataset, b.dataset} != {"pnnl", "osm"}:
        return False
    p, o = (a, b) if a.dataset == "pnnl" else (b, a)
    ptyp, pnum = _num_id(p.key)
    otyp, onum = _num_id(o.key)
    if pnum != onum:
        return False
    compatible = (ptyp == "point" and otyp == "node") or (ptyp != "point" and otyp in ("way", "relation"))
    return compatible and dist_m(a, b) <= R_SAME_ELEMENT


class _UF:
    def __init__(self, feats: list[Feature]):
        self.parent = list(range(len(feats)))
        self.ops = [{norm_org(f.fact("operator"))} - {""} for f in feats]
        self.epoch = [f.dataset == "epoch" for f in feats]
        self.bbox = [(f.lat, f.lon, f.lat, f.lon) for f in feats]

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def can_union(self, i: int, j: int) -> bool:
        ri, rj = self.find(i), self.find(j)
        if ri == rj:
            return False
        if self.epoch[ri] and self.epoch[rj]:
            return False
        a, b = self.ops[ri], self.ops[rj]
        if a and b and not any(orgs_match(x, y) for x in a for y in b):
            return False
        return _diag_m(_merge_bbox(self.bbox[ri], self.bbox[rj])) <= MAX_CAMPUS_DIAG

    def union(self, i: int, j: int, force: bool = False) -> None:
        if not force and not self.can_union(i, j):
            return
        ri, rj = self.find(i), self.find(j)
        if ri == rj:
            return
        self.parent[rj] = ri
        self.ops[ri] |= self.ops[rj]
        self.bbox[ri] = _merge_bbox(self.bbox[ri], self.bbox[rj])
        self.epoch[ri] = self.epoch[ri] or self.epoch[rj]


def _merge_bbox(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _diag_m(bb) -> float:
    dlat = (bb[2] - bb[0]) * 111_000
    dlon = (bb[3] - bb[1]) * 111_000 * math.cos(math.radians((bb[0] + bb[2]) / 2))
    return math.hypot(dlat, dlon)


def _grid(feats: list[Feature], cell_deg: float) -> dict[tuple[int, int], list[int]]:
    g = defaultdict(list)
    for i, f in enumerate(feats):
        g[(int(f.lat // cell_deg), int(f.lon // cell_deg))].append(i)
    return g


def _neighbors(feats, grid, i, cell_deg, reach_cells=1):
    f = feats[i]
    cx, cy = int(f.lat // cell_deg), int(f.lon // cell_deg)
    for dx in range(-reach_cells, reach_cells + 1):
        for dy in range(-reach_cells, reach_cells + 1):
            for j in grid.get((cx + dx, cy + dy), ()):
                if j > i:
                    yield j


def campus_radius(f: Feature) -> float:
    if f.kind != "campus" or not f.area_m2:
        return 0.0
    return math.sqrt(f.area_m2 / math.pi) + CAMPUS_PAD


def cluster(feats: list[Feature]) -> list[list[Feature]]:
    # Drop duplicate keys (a feature near a state line can appear in two state extracts).
    uniq: dict[str, Feature] = {}
    for f in feats:
        uniq.setdefault(f.key, f)
    feats = sorted(uniq.values(), key=lambda f: f.key)
    base = [i for i, f in enumerate(feats) if f.dataset != "epoch"]
    uf = _UF(feats)
    cell = 0.012  # ~1.3 km
    grid = _grid([feats[i] for i in base], cell)
    idx = {k: base[k] for k in range(len(base))}
    sub = [feats[i] for i in base]

    # Pass 1: same element (always), then spatial rules.
    for a in range(len(sub)):
        for b in _neighbors(sub, grid, a, cell):
            fa, fb = sub[a], sub[b]
            if same_element(fa, fb):
                uf.union(idx[a], idx[b], force=True)
    for a in range(len(sub)):
        for b in _neighbors(sub, grid, a, cell):
            fa, fb = sub[a], sub[b]
            if fa.fact("status") != fb.fact("status"):
                continue
            d = dist_m(fa, fb)
            r = max(campus_radius(fa), campus_radius(fb))
            oa, ob = norm_org(fa.fact("operator")), norm_org(fb.fact("operator"))
            if (r and d <= r) or (orgs_match(oa, ob) and d <= R_SAME_OPERATOR) or d <= R_ADJOIN:
                uf.union(idx[a], idx[b])
    # A very large campus reaches past the neighboring grid cells: compare it with everything inside its radius.
    for a, fa in enumerate(sub):
        r = campus_radius(fa)
        if r > R_SAME_OPERATOR:
            for b, fb in enumerate(sub):
                if a != b and fa.fact("status") == fb.fact("status") and dist_m(fa, fb) <= r:
                    uf.union(idx[a], idx[b])

    # Pass 2: attach Epoch sites.
    groups = defaultdict(list)
    for i in base:
        groups[uf.find(i)].append(i)
    for i, f in enumerate(feats):
        if f.dataset != "epoch":
            continue
        approx = "location_approximate" in f.flags
        radius = EPOCH_R_APPROX if approx else EPOCH_R_STREET
        names = [norm_org(f.fact("owner")), norm_org(f.fact("name"))]
        best, best_score, near = None, 0, []
        for root, members in groups.items():
            dmin = min(dist_m(f, feats[m]) for m in members)
            if dmin > radius:
                continue
            if dmin <= EPOCH_R_NEAREST:
                near.append(root)
            cand = {norm_org(feats[m].fact(k)) for m in members for k in ("operator", "owner", "name")} - {""}
            score = max((fuzz.token_set_ratio(n, c) for n in names if n for c in cand), default=0)
            if score >= 70 and score > best_score:
                best, best_score = root, score
        if best is None and not approx and len(near) == 1:
            best = near[0]
        if best is not None and uf.can_union(best, i):
            uf.union(best, i)          # best stays the root
            groups[best].append(i)

    out = defaultdict(list)
    for i, f in enumerate(feats):
        out[uf.find(i)].append(f)
    return [sorted(v, key=lambda f: f.key) for v in out.values()]


# ---------------------------------------------------------------- project assembly

def _pick_location(members: list[Feature]) -> Feature:
    def rank(f: Feature):
        kind = {"campus": 0, "building": 1, "site": 2, "point": 3}.get(f.kind, 4)
        approx = 1 if "location_approximate" in f.flags else 0
        ds = {"osm": 0, "pnnl": 1, "epoch": 2}[f.dataset]
        return (approx, kind, -(f.area_m2 or 0), ds, f.key)
    return sorted(members, key=rank)[0]


def _most_common(members, field, prefer=None):
    vals = Counter()
    srcs = defaultdict(set)
    for f in members:
        v = f.fact(field)
        if v:
            vals[v] += 1
            srcs[v].update(f.facts[field].sources)
    if prefer:
        for f in members:
            if f.dataset == prefer and f.fact(field):
                return f.fact(field), sorted(f.facts[field].sources)
    if not vals:
        return None, []
    v = sorted(vals.items(), key=lambda kv: (-kv[1], str(kv[0])))[0][0]
    return v, sorted(srcs[v])


def split_by_record(group: list[Feature], registry: dict[str, str]) -> list[tuple[list[Feature], list[str]]]:
    """Never merge existing records automatically: if a group holds features already assigned to two or
    more record ids, split it back by id. Unassigned features join the nearest assigned one.
    Returns [(members, other_ids_to_flag)]."""
    ids = sorted({registry[f.key] for f in group if f.key in registry})
    if len(ids) <= 1:
        return [(group, [])]
    buckets: dict[str, list[Feature]] = {i: [] for i in ids}
    assigned = [f for f in group if f.key in registry]
    for f in group:
        if f.key in registry:
            buckets[registry[f.key]].append(f)
        else:
            near = min(assigned, key=lambda a: dist_m(a, f))
            buckets[registry[near.key]].append(f)
    return [(buckets[i], [j for j in ids if j != i]) for i in ids]


def build_project(members: list[Feature], registry: dict[str, str], boundary_source: str,
                  taken: set[str] | None = None, duplicate_of: list[str] | None = None) -> tuple[Project, list[str]]:
    """Returns (project, notes). `taken` holds ids already used in this build."""
    taken = taken if taken is not None else set()
    notes = []
    keys = [f.key for f in members]
    known = sorted({registry[k] for k in keys if k in registry})
    anchor = _pick_location(members)
    flags = [f"possible_duplicate:{k}" for k in (duplicate_of or [])]
    free = [k for k in known if k not in taken]
    if free:
        pid = free[0]
    else:
        pid = stable_id(anchor.key)
        n = 2
        while pid in taken:
            pid = stable_id(f"{anchor.key}#{n}")
            n += 1
        if known:   # this group split off an existing record
            flags += [f"split_from:{k}" for k in known]
            notes.append(f"{pid}: split from {known}; flagged for review")
    taken.add(pid)
    for k in keys:
        registry[k] = pid

    fs: dict[str, list[str]] = {}
    d: dict = {"id": pid}

    def put(field, value, sources):
        if value is None or value == "" or not sources:
            return
        d[field] = value
        fs[field] = sorted(set(sources))

    epoch = next((f for f in members if f.dataset == "epoch"), None)
    # Identity
    name, nsrc = (epoch.fact("name"), epoch.facts["name"].sources) if epoch else _most_common(members, "name")
    put("name", name, nsrc)
    aliases = sorted({f.fact("name") for f in members if f.fact("name") and f.fact("name") != name}
                     | {f.fact("alias") for f in members if f.fact("alias")})
    if aliases:
        asrc = sorted({s for f in members for k in ("name", "alias") if f.fact(k) in aliases for s in f.facts[k].sources})
        put("aliases", aliases[:8], asrc)
    put("operator", *_most_common(members, "operator"))
    put("owner", *_most_common(members, "owner", prefer="epoch"))
    if epoch and epoch.fact("end_user"):
        put("end_user", epoch.fact("end_user"), epoch.facts["end_user"].sources)
        d["end_user_disclosed"] = True
    # Location
    put("lat", anchor.lat, anchor.facts["lat"].sources)
    put("lon", anchor.lon, anchor.facts["lon"].sources)
    put("location_precision", anchor.fact("location_precision"), anchor.facts["location_precision"].sources)
    d["location_approximate"] = "location_approximate" in anchor.flags
    addr_src = epoch if epoch and epoch.fact("address") else next((f for f in members if f.fact("address")), None)
    if addr_src:
        put("address", addr_src.fact("address"), addr_src.facts["address"].sources)
    mun = next((f for f in ([epoch] if epoch else []) + members if f and f.fact("municipality")), None)
    if mun:
        put("municipality", mun.fact("municipality"), mun.facts["municipality"].sources)
    st = geo.state_for(anchor.lat, anchor.lon) or anchor.state
    put("state", st, anchor.facts["lat"].sources + [boundary_source])
    cty = geo.county_for(anchor.lat, anchor.lon) if not d["location_approximate"] else None
    if cty:
        put("county", cty["NAMELSAD"], [boundary_source])
        put("county_fips", cty["GEOID"], [boundary_source])
    # Status. Epoch AI's dated timeline comes first for its sites. Otherwise the most recent dated
    # observation wins (a current OSM extract over the Atlas snapshot built from older OSM data);
    # among equally recent ones, the main site (the location anchor, else the best-ranked member).
    if epoch:
        status_src = epoch
    else:
        dated = [f for f in members if f.fact("status")]
        latest = max(str(f.fact("status_as_of") or "") for f in dated)
        recent = [f for f in dated if str(f.fact("status_as_of") or "") == latest]
        status_src = anchor if anchor in recent else _pick_location(recent)
    for fld in ("status", "status_detail", "status_as_of", "stage", "construction_start_date"):
        if status_src.fact(fld) is not None:
            put(fld, status_src.fact(fld), status_src.facts[fld].sources)
    if "construction_start_date" in d:
        d["construction_start_date_is_expected"] = False
    shown = d.get("status")
    shown_sid = status_src.facts["status"].sources[0]
    differing = [f for f in members if f is not status_src and f.fact("status") and f.fact("status") != shown]
    if differing:
        vals = [ConflictValue(value=shown, source_id=shown_sid)]
        for f in sorted(differing, key=lambda f: f.key):
            if all(v.value != f.fact("status") for v in vals):
                vals.append(ConflictValue(value=f.fact("status"), source_id=f.facts["status"].sources[0]))
        other_source = any(f.facts["status"].sources[0] != shown_sid for f in differing)
        if not other_source:
            note = "buildings in this group differ in status; showing the main site"
        elif epoch:
            note = "sources differ; showing the dated Epoch AI timeline"
        else:
            note = "sources differ; showing the most recent dated source"
        d.setdefault("conflicts", []).append(
            Conflict(field="status", values=vals, displayed_source_id=shown_sid, note=note))
    # Size
    if epoch:
        for fld in ("mw_facility", "mw_basis", "cost_estimate_usd", "cost_estimate_by"):
            if epoch.fact(fld) is not None:
                put(fld, epoch.fact(fld), epoch.facts[fld].sources)
    blds, bsrc = set(), set()
    for f in members:
        if f.kind == "building":
            blds.add(_num_id(f.key)[1])
            bsrc.update(f.facts["status"].sources)
    if blds:
        put("buildings", len(blds), sorted(bsrc))
    # Provenance
    d["field_sources"] = fs
    d["sources"] = sorted({s for v in fs.values() for s in v})
    loc = {}
    for f in [anchor] + members:
        for sid, url in f.locators.items():
            loc.setdefault(sid, url)
    d["source_locators"] = loc
    d["dataset_keys"] = keys
    d["review_flags"] = flags
    return Project.model_validate(d), notes
