"""Build: datasets -> campus projects -> research overlay -> validation -> master store -> site JSON.

Run: python -m tracker build
Idempotent: the same inputs give byte-identical outputs (except timestamps in manifest.json).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from tracker import geo, policies
from tracker.config import MASTER, excluded_map_keys
from tracker.ingest import census_c30, epoch, osm_features, pnnl_atlas
from tracker.models import ChangeLogEntry, Policy, Project, Source, fact_fields
from tracker.publish import site
from tracker.resolve import campus
from tracker.risk import engine
from tracker.signals import store as signal_store
from tracker.signals.match import Matcher
from tracker.store import (CHANGE_LOG, PROJECTS, RESEARCH_FACTS, SourceRegistry, load_registry, read_jsonl, save_registry,
                           write_jsonl)

BOUNDARY_SOURCE = Source(
    id=geo.SOURCE_COUNTIES, url=geo.SOURCE_URL, publisher="US Census Bureau",
    title="Cartographic Boundary Files 2025, states and counties (1:500,000)",
    pub_date=None, retrieved_at=datetime(2026, 12, 14, tzinfo=timezone.utc), tier=1,
    license="Public domain (US Government work)", kind="dataset",
)


def provenance_gaps(p: Project) -> list[str]:
    return [k for k in fact_fields(p) if not p.field_sources.get(k)]


# Not logged: coordinates (re-derived each build) and the date a status was last observed, which moves
# forward whenever a dataset is refreshed even though nothing about the project changed.
NOT_LOGGED = {"lat", "lon", "status_as_of"}


def diff_changes(old: dict[str, dict], new: list[Project], when: datetime) -> list[ChangeLogEntry]:
    """Field-level changes between the previous build and this one (applied_by = pipeline)."""
    out = []
    for p in new:
        prev = old.get(p.id)
        cur = p.model_dump(mode="json")
        if prev is None:
            out.append(ChangeLogEntry(date=when, project_id=p.id, field="(record)", old=None, new="created",
                                      source_id=(p.field_sources.get("status") or [None])[0], applied_by="pipeline"))
            continue
        for k in fact_fields(p):
            if k in NOT_LOGGED:
                continue
            if prev.get(k) != cur.get(k):
                out.append(ChangeLogEntry(date=when, project_id=p.id, field=k, old=prev.get(k), new=cur.get(k),
                                          source_id=(p.field_sources.get(k) or [None])[0], applied_by="pipeline"))
    return out


def diff_policies(old: dict[str, dict], new: list[Policy], when: datetime) -> list[ChangeLogEntry]:
    """Policy changes go in the same change log, with the policy id in place of a project id."""
    out = []
    for p in new:
        prev, cur = old.get(p.id), p.model_dump(mode="json")
        first = (p.source_ids or [None])[0]
        if prev is None:
            out.append(ChangeLogEntry(date=when, project_id=p.id, field="(record)", new="created", source_id=first,
                                      applied_by="research_run"))
            continue
        for k in ("policy_type", "scope", "start_date", "end_date", "duration", "exemption", "min_mw", "active"):
            if prev.get(k) != cur.get(k):
                out.append(ChangeLogEntry(date=when, project_id=p.id, field=k, old=prev.get(k), new=cur.get(k),
                                          source_id=(p.field_sources.get(k) or [first])[0], applied_by="research_run"))
    return out


OSM_SEEN = MASTER / "osm_states_loaded.json"


def run(today: date | None = None, overlay=None, baseline: bool = False, correction: bool = False) -> dict:
    """baseline=True: record no change-log entries (used for the first bulk load of a dataset)."""
    today = today or datetime.now(timezone.utc).date()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    reg = SourceRegistry()
    registry = load_registry()
    feats, held = [], []
    excluded = excluded_map_keys()
    for loader in (pnnl_atlas.load, osm_features.load):
        f, s = loader()
        feats += [x for x in f if x.key not in excluded]
        for x in s:
            reg.add(x)
    f, s, h = epoch.load(today)
    feats += f
    held += h
    for x in s:
        reg.add(x)
    reg.add(BOUNDARY_SOURCE)

    groups = sorted(campus.cluster(feats), key=lambda g: g[0].key)
    projects, notes, taken = [], [], set()
    for g in groups:
        for members, dup in campus.split_by_record(g, registry):
            p, n = campus.build_project(members, registry, BOUNDARY_SOURCE.id, taken, dup)
            projects.append(p)
            notes += n

    if overlay is not None:                       # research facts (Appendix A etc.)
        projects, h, n = overlay(projects, reg)
        held += h
        notes += n

    # Never delete automatically: a record whose features no longer appear in any source is kept as it
    # was, and flagged for a person to review with `python -m tracker review`. The one exception is a record
    # whose every map element a person has ruled out in config/map_exclusions.yaml.
    old_records = {r["id"]: r for r in read_jsonl(PROJECTS)}
    present = {p.id for p in projects}
    removed = []
    for pid, rec in sorted(old_records.items()):
        if pid not in present and rec["dataset_keys"] and set(rec["dataset_keys"]) <= excluded:
            removed.append(rec)
        elif pid not in present:
            flag = "missing_from_latest_sources"
            rec["review_flags"] = sorted(set(rec.get("review_flags", [])) | {flag})
            projects.append(Project.model_validate(rec))
            notes.append(f"{pid}: not in the latest source data; kept and flagged for review")

    # The map and stats cover the 50 states and DC; other places are held back with a reason.
    from tracker.publish.site import STATE_NAME
    keep = []
    for p in projects:
        if p.state in STATE_NAME:
            keep.append(p)
        else:
            held.append({"key": p.dataset_keys[0] if p.dataset_keys else p.id, "name": p.name or "",
                         "reason": f"outside the 50 states and DC (state {p.state or 'unknown'}); not mapped"})
    projects = keep

    pols, n = policies.build(read_jsonl(RESEARCH_FACTS), reg.by_id, today)
    notes += n
    layer = policies.state_layer(pols)
    engine.apply(projects, pols, reg.by_id, today, set(layer))

    # Signals are attached after scoring, so an unverified report can never add risk points.
    signals = signal_store.load()
    if signal_store.rematch(signals, Matcher([p.model_dump(mode="json") for p in projects])):
        signal_store.save(signals)
    stops = signal_store.possible_stops(signals, [p.model_dump(mode="json", include={"id", "status"}) for p in projects])
    shown = signal_store.published(signals, today)
    for p in projects:
        # The map's news badge follows these, so a match by a weak rule is listed in the panel but not badged.
        p.signals = [s["id"] for s in shown if p.id in s.get("matched_project_ids", []) and s["status"] == "open"
                     and (s.get("match_confidence") or 0) >= signal_store.FLAG_CONFIDENCE]
        p.possible_stop = p.id in stops
    c30, c30_source = census_c30.context()
    if c30_source:
        reg.add(c30_source)

    gaps = {p.id: provenance_gaps(p) for p in projects}
    gaps = {k: v for k, v in gaps.items() if v}
    if gaps:
        raise RuntimeError(f"provenance gaps in {len(gaps)} projects, e.g. {list(gaps.items())[:3]}")

    first_build = not PROJECTS.exists()
    old = {r["id"]: r for r in read_jsonl(PROJECTS)}
    changes = read_jsonl(CHANGE_LOG, ChangeLogEntry)
    new_changes = diff_changes(old, projects, now)
    research_ids = {p.id for p in projects if any(k.startswith("new:") for k in p.dataset_keys)}
    fact_by = {f["source_id"]: f["applied_by"] for f in read_jsonl(RESEARCH_FACTS)}
    for c in new_changes:
        if c.source_id in fact_by:
            c.applied_by = fact_by[c.source_id]
        elif c.project_id in research_ids:
            c.applied_by = "research_run"
        c.correction = correction and c.applied_by == "pipeline"
    new_changes += [ChangeLogEntry(date=now, project_id=r["id"], field="(record)", old=r.get("name"), new="removed",
                                   source_id=(r["field_sources"].get("status") or [None])[0], applied_by="human")
                    for r in removed]
    if baseline or first_build:   # bulk dataset loads are not news; research findings still are
        new_changes = [c for c in new_changes if c.applied_by != "pipeline"]
    # The first load of a state's OpenStreetMap extract is a bulk load too: its pipeline changes in that
    # state are not logged as news. Later changes from the same extract are.
    osm_now = osm_features.loaded_states()
    seen = set(json.loads(OSM_SEEN.read_text(encoding="utf-8"))) if OSM_SEEN.exists() else set(osm_now)
    first_load = osm_now - seen
    bulk = {}
    if first_load:
        state_of = {p.id: p.state for p in projects}
        for c in new_changes:
            st = state_of.get(c.project_id)
            if c.applied_by == "pipeline" and st in first_load:
                b = bulk.setdefault(st, {"new": set(), "updated": set()})
                b["new" if c.field == "(record)" else "updated"].add(c.project_id)
        bulk = {st: {k: sorted(v) for k, v in bulk.get(st, {"new": [], "updated": []}).items()} for st in sorted(first_load)}
        new_changes = [c for c in new_changes if c.applied_by != "pipeline" or state_of.get(c.project_id) not in first_load]
    OSM_SEEN.write_text(json.dumps(sorted(osm_now | seen)), encoding="utf-8")
    pol_changes = diff_policies({r["id"]: r for r in read_jsonl(policies.POLICIES)}, pols, now)
    for c in pol_changes:
        c.applied_by = fact_by.get(c.source_id, c.applied_by)
    new_changes += pol_changes
    if new_changes:
        changes += new_changes
        write_jsonl(CHANGE_LOG, changes, key=lambda c: (c.date.isoformat(), c.project_id, c.field))

    write_jsonl(PROJECTS, projects, key=lambda p: p.id)
    write_jsonl(policies.POLICIES, pols, key=lambda p: p.id)
    reg.save()
    save_registry(registry)
    (MASTER / "held_back.json").write_text(json.dumps(sorted(held, key=lambda h: h["key"]), indent=1), encoding="utf-8")

    res = site.write(projects, reg.by_id, changes, today, state_layer=layer, signals=shown, context={"census_c30": c30},
                     local_policies=[p for p in pols if p.level == "local"])
    return {"features": len(feats), "projects": len(projects), "held_back": len(held), "notes": notes,
            "missing_sources": res["missing_sources"], "us": res["states"]["US"], "changes": new_changes, "bulk": bulk,
            "published_changed": res["changed"], "possible_stops": {k: [s.id for s in v] for k, v in stops.items()}}
