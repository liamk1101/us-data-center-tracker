"""Research facts: proposals that passed the verification gate, applied on top of the dataset layer.

Storage: data/master/research_facts.jsonl, one accepted fact per line:
  {id, target, field, value, source_id, applied_by, applied_at, notes}
`target` is an existing project id or "new:<key>" for a record the research created.
Human-pending proposals live in review/pending_human.json until a person confirms or rejects them
with `python -m tracker review`.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timezone

from tracker import geo, geocode, net
from tracker.config import REVIEW
from tracker.models import DATED_FIELDS, Conflict, ConflictValue, Litigation, Permit, Project, Source
from tracker.store import RESEARCH_FACTS, SourceRegistry, read_jsonl, stable_id, write_jsonl
from tracker.verify.gate import POLICY_PREFIXES, Change, Verdict, host_of, parse_date_value

PENDING = REVIEW / "pending_human.json"
REJECTED = REVIEW / "rejected.json"

LIST_FIELDS = {"aliases", "opposition_groups"}
BOOL_FIELDS = {"officials_opposed", "end_user_disclosed"}
EXPECTED_FLAG = {"announced_date", "application_date", "approval_date", "construction_start_date", "construction_end_date",
                 "energization_date"}
# When a research value and a dataset value disagree, research (a cited document) is displayed.


def change_id(target: str, field: str, value, url: str) -> str:
    h = hashlib.sha1(json.dumps([target, field, str(value), url]).encode()).hexdigest()[:12]
    return f"chg-{h}"


def source_id_for(url: str, pub_date: date | None) -> str:
    h = hashlib.sha1(url.encode()).hexdigest()[:8]
    return f"src-{host_of(url).replace('.', '-')}-{pub_date.isoformat() if pub_date else 'nd'}-{h}"


def _date(v):
    if v in (None, "", "null"):
        return None
    return date.fromisoformat(str(v)[:10])


def _pub_str(ch: Change) -> str | None:
    if not ch.pub_date:
        return None
    return {"year": f"{ch.pub_date.year}", "month": ch.pub_date.isoformat()[:7]}.get(ch.pub_date_precision,
                                                                                    ch.pub_date.isoformat())


def changes_from_research(doc: dict) -> list[Change]:
    """Adapter for review/seed/appendix_a_research.json (research agent output)."""
    out = []
    for proj in doc.get("projects", []):
        target = f"new:{proj['key']}"
        for f in proj.get("facts", []):
            out.append(Change(
                id=change_id(target, f["field"], f.get("value"), f["url"]), target=target, field=f["field"],
                value=f.get("value"), url=f["url"], publisher=f.get("publisher") or host_of(f["url"]),
                title=f.get("title") or "", pub_date=_date(f.get("pub_date")),
                excerpt=f.get("evidence_excerpt") or "", notes=f.get("notes") or "",
            ))
    return out


def research_keys() -> dict[str, str]:
    """Project id -> "new:<key>" for records research created, so a later fact that targets the id joins
    the record's other facts (and corroborates them) instead of looking like a different project."""
    return {stable_id("research:" + t[4:]): t
            for t in {f["target"] for f in read_jsonl(RESEARCH_FACTS)} if t.startswith("new:")}


def changes_from_file(doc: dict) -> list[Change]:
    """Generic propose format: {"changes": [{target, field, value, url, publisher, title, pub_date,
    evidence_excerpt, notes, expected}]}. `expected: true` marks a date the source gives as planned."""
    out = []
    keys = research_keys()
    for c in doc.get("changes", []):
        c = {**c, "target": keys.get(c["target"], c["target"])}
        exp = bool(c.get("expected"))
        pub, pub_prec = (parse_date_value(c["pub_date"]) if c.get("pub_date") not in (None, "", "null") else (None, "day"))
        cid = change_id(c["target"], c["field"], c.get("value"), c["url"]) + ("e" if exp else "")
        out.append(Change(
            id=cid, target=c["target"], field=c["field"],
            value=c.get("value"), url=c["url"], publisher=c.get("publisher") or host_of(c["url"]),
            title=c.get("title") or "", pub_date=pub, pub_date_precision=pub_prec,
            excerpt=c.get("evidence_excerpt") or "", notes=c.get("notes") or "", expected=exp,
            fact_date=_date(c.get("fact_date")), date_excerpt=c.get("date_excerpt") or "",
        ))
    return out


def prior_verdicts(reg: SourceRegistry | None = None) -> list[Verdict]:
    """Facts accepted in earlier runs, as passing Verdicts, so they can corroborate new proposals."""
    reg = reg or SourceRegistry()
    out = []
    for f in read_jsonl(RESEARCH_FACTS):
        src = reg.by_id.get(f["source_id"])
        if not src:
            continue
        ch = Change(id=f["id"], target=f["target"], field=f["field"], value=f["value"], url=src.url,
                    publisher=src.publisher, title=src.title, pub_date=src.pub_date,
                    excerpt=src.evidence_excerpt or "", expected=bool(f.get("expected")))
        out.append(Verdict(change=ch, ok=True, tier=src.tier, domain=host_of(src.url)))
    return out


def _fact_date(ch: Change) -> dict:
    return {"fact_date": ch.fact_date.isoformat()} if ch.fact_date else {}


def source_from_change(ch: Change, tier: int, retrieved: datetime) -> Source:
    return Source(
        id=source_id_for(ch.url, ch.pub_date), url=ch.url, publisher=ch.publisher, title=ch.title or ch.publisher,
        pub_date=ch.pub_date, pub_date_precision=None if ch.pub_date_precision == "day" else ch.pub_date_precision,
        retrieved_at=retrieved, tier=tier, license=None,
        evidence_excerpt=ch.excerpt, kind="document",
    )


def record_verdicts(verdicts: list[Verdict], applied_by: str = "research_run") -> dict:
    """Persist results: accepted -> research_facts.jsonl (+ sources), rejected -> review/rejected.json,
    pending -> review/pending_human.json. Idempotent: re-proposing the same change changes nothing."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    reg = SourceRegistry()
    facts = {f["id"]: f for f in read_jsonl(RESEARCH_FACTS)}
    rejected = {r["id"]: r for r in (json.loads(REJECTED.read_text(encoding="utf-8")) if REJECTED.exists() else [])}
    pending = {r["id"]: r for r in (json.loads(PENDING.read_text(encoding="utf-8")) if PENDING.exists() else [])}
    counts = defaultdict(int)
    for vd in verdicts:
        ch = vd.change
        base = {"id": ch.id, "target": ch.target, "field": ch.field, "value": ch.value, "url": ch.url,
                "publisher": ch.publisher, "title": ch.title, "pub_date": _pub_str(ch),
                "evidence_excerpt": ch.excerpt, "notes": "; ".join([ch.notes] + vd.notes).strip("; "),
                **({"expected": True} if ch.expected else {}), **_fact_date(ch),
                **({"date_excerpt": ch.date_excerpt} if ch.date_excerpt else {})}
        if vd.ok:
            src = source_from_change(ch, vd.tier, now)
            reg.add(src)
            if ch.id not in facts:
                facts[ch.id] = {"id": ch.id, "target": ch.target, "field": ch.field, "value": ch.value,
                                "source_id": src.id, "applied_by": applied_by, "applied_at": now.isoformat(),
                                "notes": base["notes"], **({"expected": True} if ch.expected else {}), **_fact_date(ch)}
            elif ch.fact_date and not facts[ch.id].get("fact_date"):   # a later run dated a known fact
                facts[ch.id].update(_fact_date(ch))
            pending.pop(ch.id, None)
            rejected.pop(ch.id, None)
            counts["accepted"] += 1
        elif vd.pending_human:
            if ch.id not in facts:
                pending[ch.id] = {**base, "tier": vd.tier, "reason": vd.reason, "queued_at": now.isoformat()}
            counts["pending_human"] += 1
        elif vd.reason and vd.reason.startswith("not fetched"):
            pending.pop(ch.id, None)
            counts["covered_by_other_source"] += 1
        else:
            if ch.id not in facts:
                rejected[ch.id] = {**base, "reason": vd.reason, "rejected_at": now.isoformat()}
            counts["rejected"] += 1
    write_jsonl(RESEARCH_FACTS, facts.values(), key=lambda f: f["id"])
    reg.save()
    REJECTED.write_text(json.dumps(sorted(rejected.values(), key=lambda r: r["id"]), indent=1, ensure_ascii=False), encoding="utf-8")
    PENDING.write_text(json.dumps(sorted(pending.values(), key=lambda r: r["id"]), indent=1, ensure_ascii=False), encoding="utf-8")
    return dict(counts)


# ---------------------------------------------------------------- overlay onto projects

def _coerce(field: str, v):
    if field in DATED_FIELDS:
        return parse_date_value(v)[0]
    if field == "status_as_of":
        return _date(v)
    if field in ("cost_disclosed_usd", "mw_it", "mw_facility", "sq_ft", "acres"):
        return float(v)
    if field == "buildings":
        return int(float(v))
    if field in BOOL_FIELDS:
        return v if isinstance(v, bool) else str(v).lower() in ("true", "yes", "1")
    return v


def _locate(vals: dict, srcs: dict, reg: SourceRegistry, client) -> dict | None:
    """Location for a new research record: address -> Census geocoder; else municipality -> Gazetteer;
    else county -> point inside the county polygon. Approximate locations are marked."""
    st = vals.get("state")
    if vals.get("address"):
        g = geocode.geocode(f"{vals['address']}, {vals.get('municipality') or ''}, {st}".replace(", ,", ","), client)
        # The geocoder returns its nearest match, which can be a similar street in another county.
        same_county = not vals.get("county") or geocode._norm_county(g.county if g else None) == geocode._norm_county(vals["county"])
        if g and g.precision == "street" and g.state == st and same_county:
            return {"lat": g.lat, "lon": g.lon, "precision": "street", "approx": g.approximate,
                    "src": srcs["address"] + [g.source_id]}
    if vals.get("municipality"):
        hit = geocode.place_point(vals["municipality"], st, vals.get("county"))
        if hit:
            return {"lat": hit[0], "lon": hit[1], "precision": "municipality", "approx": True,
                    "src": srcs["municipality"] + [hit[3]]}
    if vals.get("county"):
        hit = geo.county_point(vals["county"], st)
        if hit:
            return {"lat": hit[0], "lon": hit[1], "precision": "county", "approx": True,
                    "src": srcs["county"] + [geo.SOURCE_COUNTIES]}
    return None


def preview_locations(changes: list[Change], network: bool = False) -> list[str]:
    """For each new record in a proposal file: will it get a location, and at what precision?"""
    from tracker.store import SourceRegistry as _Reg
    vals: dict[str, dict] = defaultdict(dict)
    for ch in changes:
        if ch.target.startswith("new:") and ch.field in ("status", "state", "address", "municipality", "county"):
            vals[ch.target].setdefault(ch.field, ch.value)
    out = []
    client = net.client() if network else None
    try:
        for target, v in sorted(vals.items()):
            missing = [k for k in ("status", "state") if k not in v]
            if missing:
                out.append(f"LOCATION  {target}: missing {missing}; the record would be held back")
                continue
            if v.get("address") and not network:
                out.append(f"LOCATION  {target}: address given (geocoded at build; run --verify-only to check)")
                continue
            srcs = {k: ["preview"] for k in v}
            loc = _locate(v if network else {k: x for k, x in v.items() if k != "address"}, srcs, _Reg(), client)
            out.append(f"LOCATION  {target}: " + (f"{loc['precision']}{' (approximate)' if loc['approx'] else ''}"
                                                 if loc else "NOT FOUND: give a municipality or county the "
                                                             "Census files know, or an address with a street number"))
    finally:
        if client:
            client.close()
    return out


GEO_SOURCES = {
    geocode.SOURCE_GAZETTEER_COUSUB: dict(
        url="https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
        title="2025 Gazetteer Files: County Subdivisions (internal points)"),
}


def overlay(projects: list[Project], reg: SourceRegistry, today: date | None = None):
    """Apply research facts. Returns (projects, [], notes)."""
    facts = read_jsonl(RESEARCH_FACTS)
    notes, held = [], []
    by_target = defaultdict(list)
    for f in facts:
        if not f["target"].startswith(POLICY_PREFIXES):    # policies are built in tracker.policies
            by_target[f["target"]].append(f)
    index = {p.id: p for p in projects}
    now = datetime.now(timezone.utc).replace(microsecond=0)
    for sid, meta in GEO_SOURCES.items():
        if sid not in reg.by_id:
            reg.add(Source(id=sid, url=meta["url"], publisher="US Census Bureau", title=meta["title"], pub_date=None,
                           retrieved_at=now, tier=1, license="Public domain (US Government work)", kind="geocoder"))
    with net.client() as client:
        for target, fs in sorted(by_target.items()):
            vals, srcs, multi = {}, defaultdict(list), defaultdict(list)
            # Most authoritative tier first; within a tier, the most recent dated source; undated sources last.
            def _rank(f):
                src = reg.by_id[f["source_id"]]
                return (src.tier, -(src.pub_date.toordinal() if src.pub_date else 0), f["id"])
            for f in sorted(fs, key=_rank):
                fld, v = f["field"], _coerce(f["field"], f["value"])
                if fld in ("permits", "litigation"):      # each fact is its own entry
                    vals.setdefault(fld, True)
                    continue
                multi[fld].append((v, f["source_id"]))
                if fld in LIST_FIELDS:
                    vals.setdefault(fld, [])
                    for x in (v if isinstance(v, list) else [v]):
                        if x not in vals[fld]:
                            vals[fld].append(x)
                    srcs[fld].append(f["source_id"])
                elif fld not in vals:
                    vals[fld] = v
                    srcs[fld].append(f["source_id"])
                elif vals[fld] == v:
                    srcs[fld].append(f["source_id"])
            conflicts = []
            for fld, items in multi.items():
                distinct = {str(v) for v, _ in items}
                if fld not in LIST_FIELDS and len(distinct) > 1:
                    shown = reg.by_id[srcs[fld][0]]
                    same_tier = sum(1 for _, s in items if reg.by_id[s].tier == shown.tier) > 1
                    conflicts.append(Conflict(field=fld, values=[ConflictValue(value=v if isinstance(v, (str, int, float)) else str(v), source_id=s) for v, s in items],
                                              displayed_source_id=srcs[fld][0],
                                              note=("sources differ; showing the most recent dated source" if same_tier
                                                    else "sources differ; showing the most authoritative source")))
            if target.startswith("new:"):
                missing = [k for k in ("status", "state") if k not in vals]
                loc = None if missing else _locate(vals, srcs, reg, client)
                if missing or loc is None:
                    held.append({"key": target, "reason": f"incomplete research record: missing {missing or ['location']}"})
                    continue
                pid = stable_id("research:" + target[4:])
                d = {"id": pid, "lat": loc["lat"], "lon": loc["lon"], "location_precision": loc["precision"],
                     "location_approximate": loc["approx"]}
                fsrc = {"lat": loc["src"], "lon": loc["src"], "location_precision": loc["src"]}
                # County from the boundary file only when the point is precise, or when it agrees with a
                # county the sources state (a town's center can sit in a different county than the site).
                cty = geo.county_for(loc["lat"], loc["lon"])
                stated = (vals.get("county") or "").lower().replace(" county", "").replace(" parish", "").strip()
                if cty and (not loc["approx"] or stated == (cty["NAME"] or "").lower()):
                    d["county_fips"] = cty["GEOID"]
                    fsrc["county_fips"] = [geo.SOURCE_COUNTIES]
                    if "county" not in vals or stated == (cty["NAME"] or "").lower():
                        vals["county"] = cty["NAMELSAD"]
                        srcs["county"] = sorted(set(srcs.get("county", [])) | {geo.SOURCE_COUNTIES})
            else:
                if target not in index:
                    notes.append(f"research facts target unknown project {target}")
                    continue
                d = index[target].model_dump()
                fsrc = dict(d["field_sources"])
            shown_fact = {}
            # Most authoritative tier first; within a tier, the most recent dated source; undated sources last.
            def _rank(f):
                src = reg.by_id[f["source_id"]]
                return (src.tier, -(src.pub_date.toordinal() if src.pub_date else 0), f["id"])
            for f in sorted(fs, key=_rank):
                shown_fact.setdefault(f["field"], f)
            for fld, v in vals.items():
                if fld == "litigation":
                    d["litigation"] = []
                    for f in sorted((f for f in fs if f["field"] == "litigation"), key=_rank):
                        lv = f["value"] if isinstance(f["value"], dict) else {"description": str(f["value"]), "status": "as described in source"}
                        d["litigation"].append(Litigation(description=lv["description"], status=lv["status"],
                                                          date=_date(lv.get("date")), source_id=f["source_id"]).model_dump())
                    fsrc[fld] = sorted({f["source_id"] for f in fs if f["field"] == "litigation"})
                    continue
                if fld == "permits":
                    for f in fs:
                        if f["field"] == "permits":
                            pv = dict(f["value"])
                            d.setdefault("permits", []).append(Permit(
                                type=pv["type"], agency=pv["agency"], status=pv["status"],
                                date=_date(pv.get("date")), source_id=f["source_id"]).model_dump())
                    fsrc[fld] = sorted({f["source_id"] for f in fs if f["field"] == "permits"})
                    continue
                old_v, old_src = d.get(fld), (fsrc.get(fld) or [None])[0]
                if (not target.startswith("new:") and fld not in LIST_FIELDS and old_v not in (None, "", [])
                        and old_src and str(old_v) != str(v) and not any(c.field == fld for c in conflicts)):
                    # A cited document is shown over a dataset value; both are kept.
                    conflicts.append(Conflict(field=fld, values=[
                        ConflictValue(value=v if isinstance(v, (str, int, float)) else str(v), source_id=srcs[fld][0]),
                        ConflictValue(value=old_v if isinstance(old_v, (str, int, float)) else str(old_v), source_id=old_src)],
                        displayed_source_id=srcs[fld][0], note="sources differ; showing the cited document"))
                d[fld] = v
                fsrc[fld] = sorted(set(srcs[fld]))
                if fld in DATED_FIELDS:
                    d[f"{fld}_precision"] = parse_date_value(shown_fact[fld]["value"])[1]
                if fld in EXPECTED_FLAG:
                    d[f"{fld}_is_expected"] = bool(shown_fact[fld].get("expected"))
            if "end_user" in vals:         # a named end user outranks an older "not disclosed"
                d["end_user_disclosed"] = True
            mine = {c.field for c in conflicts}
            d["conflicts"] = [c.model_dump() for c in conflicts] + [c for c in d.get("conflicts", []) if isinstance(c, dict) and c["field"] not in mine]
            d["field_sources"] = fsrc
            d["sources"] = sorted({s for v in fsrc.values() for s in v} | {c["displayed_source_id"] for c in d["conflicts"]})
            d["last_verified"] = max(datetime.fromisoformat(f["applied_at"]) for f in fs)
            d.setdefault("dataset_keys", [target])
            p = Project.model_validate(d)
            index[p.id] = p
    if held:
        notes.append(f"held back research records: {held}")
    return list(index.values()), held, notes
