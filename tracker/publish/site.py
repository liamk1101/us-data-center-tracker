"""Write data/published/*.json for the site (contract: docs/DATA_DICTIONARY.md).

Definitions (also shown in the stats-bar tooltips):
- Existing / Under construction / Planned: counts of non-stopped projects by status.
- $ disclosed: sum of cost_disclosed_usd over PIPELINE projects (planned + under construction), with
  coverage "cost disclosed for X of N pipeline projects". Third-party estimates are never included here.
- Total MW: sum over non-stopped projects of mw_facility (or mw_it where only that is stated).
- Stopped in last 12 months: stopped projects whose decision_date is within 365 days of the run date.
- High or Critical: pipeline projects with risk_tier high or critical.
Projects omit keys whose value is null or empty: a missing key means null ("Not disclosed").
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from tracker.config import CONFIG, PUBLISHED
from tracker.geocode import FIPS_TO_USPS, USPS
from tracker.models import ChangeLogEntry, Project, Source

SCHEMA_VERSION = 1
PIPELINE = {"planned", "under_construction"}

STATE_NAME = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

ATTRIBUTION = [
    {"text": "Contains information from OpenStreetMap and the PNNL IM3 Open Source Data Center Atlas, available under the ODbL.",
     "url": "https://www.openstreetmap.org/copyright"},
    {"text": "Includes data from Epoch AI, AI data centers dataset (CC BY 4.0).", "url": "https://epoch.ai/data/ai-data-centers"},
    {"text": "News discovery by the GDELT Project.", "url": "https://www.gdeltproject.org/"},
    {"text": "Boundaries and geocoding: US Census Bureau (no endorsement implied).",
     "url": "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"},
    {"text": "Published data is licensed under the ODbL.",
     "url": "https://github.com/liamk1101/us-data-center-tracker/blob/main/DATA_LICENSE"},
]


def compact(p: Project) -> dict:
    d = p.model_dump(mode="json")
    return {k: v for k, v in d.items() if v is not None and v != [] and v != {}}


def public_source(s: Source) -> dict:
    """The site never shows more than 14 words of quotation: longer stored excerpts are left out of the
    published file (they stay in data/master/sources.jsonl for verification)."""
    d = s.model_dump(mode="json")
    ex = d.get("evidence_excerpt")
    if not ex or len(ex.split()) >= 15:
        d.pop("evidence_excerpt", None)
    return d


def mw_of(p: Project) -> float | None:
    return p.mw_facility if p.mw_facility is not None else p.mw_it


def summarize(projects: list[Project], today: date) -> dict:
    cut = today - timedelta(days=365)
    counts = {"operating": 0, "under_construction": 0, "planned": 0, "stopped": 0, "stopped_last_12m": 0}
    cost, cost_n, pipe_n, mw, mw_n, hi = 0.0, 0, 0, 0.0, 0, 0
    for p in projects:
        counts[p.status] += 1
        if p.status == "stopped":
            if p.decision_date and cut <= p.decision_date <= today:
                counts["stopped_last_12m"] += 1
            continue
        m = mw_of(p)
        if m is not None:
            mw += m
            mw_n += 1
        if p.status in PIPELINE:
            pipe_n += 1
            if p.cost_disclosed_usd is not None:
                cost += p.cost_disclosed_usd
                cost_n += 1
            if p.risk_tier in ("high", "critical"):
                hi += 1
    return {"counts": counts, "cost_disclosed_usd": cost, "cost_disclosed_count": cost_n, "pipeline_count": pipe_n,
            "mw_total": mw, "mw_count": mw_n, "high_or_critical": hi}


def write(projects: list[Project], sources: dict[str, Source], changes: list[ChangeLogEntry], today: date,
          context: dict | None = None, signals: list | None = None, local_policies: list | None = None) -> dict:
    PUBLISHED.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cited = {s for p in projects for s in p.sources}
    for p in projects:
        for pm in p.permits:
            cited.add(pm.source_id)
        for lt in p.litigation:
            cited.add(lt.source_id)
        for c in p.conflicts:
            cited.update(v.source_id for v in c.values)
    for c in changes:
        if c.source_id:
            cited.add(c.source_id)
    state_policy = json.loads((CONFIG / "state_policy.json").read_text(encoding="utf-8"))
    local_policies = local_policies or []

    states = {"US": {"name": "United States", "fips": None, **summarize(projects, today), "policy": None,
                     "active_local_moratoria": sum(1 for lp in local_policies if lp.get("active"))}}
    for usps, name in STATE_NAME.items():
        sp = [p for p in projects if p.state == usps]
        states[usps] = {"name": name, "fips": USPS[usps], **summarize(sp, today),
                        "policy": state_policy.get("states", {}).get(usps),
                        "active_local_moratoria": sum(1 for lp in local_policies if lp.get("state") == usps and lp.get("active"))}

    files = {
        "projects": "projects.json", "sources": "sources.json", "states": "states.json", "changes": "changes.json",
        "signals": "signals.json", "policies": "policies.json",
        "geo_states": "geo/states.topo.json", "geo_counties": "geo/counties.topo.json",
    }
    payloads = {
        "projects.json": {"projects": [compact(p) for p in sorted(projects, key=lambda p: p.id)]},
        "sources.json": {"sources": {sid: public_source(sources[sid]) for sid in sorted(cited) if sid in sources}},
        "states.json": {"states": states},
        "changes.json": {"changes": [c.model_dump(mode="json") for c in sorted(changes, key=lambda c: (c.date, c.project_id, c.field))]},
        "signals.json": {"signals": signals or []},
        "policies.json": {"state_policy": state_policy, "local": local_policies},
    }
    for name, obj in payloads.items():
        (PUBLISHED / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    manifest = {
        "schema_version": SCHEMA_VERSION, "generated_at": now, "data_as_of": now, "last_checked": now,
        "files": files, "context": context or {"census_c30": None}, "attribution": ATTRIBUTION,
    }
    (PUBLISHED / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    missing = [n for n in cited if n not in sources]
    return {"states": states, "missing_sources": missing}
