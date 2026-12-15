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

import yaml

from tracker.config import CONFIG, PUBLISHED
from tracker.geocode import FIPS_TO_USPS, USPS
from tracker.models import ChangeLogEntry, Policy, Project, Source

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


def compact(p: Project | Policy) -> dict:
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


def is_restriction(lp: dict) -> bool:
    """Counted as an active local moratorium or ban (ballot measures are listed but not counted)."""
    return bool(lp["active"]) and lp["policy_type"] in ("ban", "moratorium")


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
          context: dict | None = None, signals: list | None = None, local_policies: list[Policy] | None = None,
          state_layer: dict[str, dict] | None = None) -> dict:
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
        for c in p.risk_components:
            cited.update(c.evidence_source_ids)
    for c in changes:
        if c.source_id:
            cited.add(c.source_id)
    layer = state_layer or {}
    for st in layer.values():
        cited.update(s for a in st["actions"] for s in a["source_ids"])
    for lp in local_policies or []:
        cited.update(lp.source_ids)
    cited.update(c["source_id"] for c in (context or {}).values() if c and c.get("source_id"))
    local_policies = [compact(lp) for lp in local_policies or []]
    risk_cfg = yaml.safe_load((CONFIG / "risk_config.yaml").read_text(encoding="utf-8"))
    state_policy = {"states": layer, "status_values": json.loads(
        (CONFIG / "state_policy.json").read_text(encoding="utf-8"))["status_values"]}

    states = {"US": {"name": "United States", "fips": None, **summarize(projects, today), "policy": None,
                     "active_local_moratoria": sum(1 for lp in local_policies if is_restriction(lp))}}
    for usps, name in STATE_NAME.items():
        sp = [p for p in projects if p.state == usps]
        states[usps] = {"name": name, "fips": USPS[usps], **summarize(sp, today),
                        "policy": layer.get(usps),
                        "active_local_moratoria": sum(1 for lp in local_policies if lp["state"] == usps and is_restriction(lp))}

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
    # `data_as_of` moves only when the published data changes; `last_checked` moves on every run.
    old = json.loads((PUBLISHED / "manifest.json").read_text(encoding="utf-8")) if (PUBLISHED / "manifest.json").exists() else {}
    changed = old.get("context") != (context or {"census_c30": None})
    for name, obj in payloads.items():
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        path = PUBLISHED / name
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            changed = True
    as_of = now if changed or not old.get("data_as_of") else old["data_as_of"]
    manifest = {
        "schema_version": SCHEMA_VERSION, "generated_at": as_of, "data_as_of": as_of, "last_checked": now,
        "files": files, "context": context or {"census_c30": None}, "attribution": ATTRIBUTION,
        "risk": {"version": risk_cfg["version"], "limited_data_threshold": risk_cfg["limited_data_threshold"],
                 "caps": {g: v["cap"] for g, v in risk_cfg["groups"].items()}, "tiers": risk_cfg["tiers"]},
    }
    (PUBLISHED / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    missing = [n for n in cited if n not in sources]
    return {"states": states, "missing_sources": missing, "changed": changed}
