"""State policies and local restrictions, built from gate-verified facts (brief sections 3 and 4.2).

Facts live in data/master/research_facts.jsonl with targets "policy:<ST>:<slug>" and "local:<ST>:<slug>".
`build(facts, sources, as_of)` returns Policy records as they stood on `as_of`, so the live site and the
backtest use the same code. Nothing here adds a fact: a policy without a verified type is dropped.
"""

from __future__ import annotations

import json
import re
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta

from tracker import geo, geocode
from tracker.config import CONFIG, MASTER
from tracker.models import Conflict, ConflictValue, Policy, Source
from tracker.verify.gate import POLICY_PREFIXES, duration_days, parse_date_value

POLICIES = MASTER / "policies.jsonl"

# Strongest first: the state's headline status is the strongest action still active.
STATE_ORDER = ["in_effect_pause", "existing_pause", "pledged_pause", "conditional_moratorium_pledged",
               "tax_incentive_pause", "grid_energization_pause", "tightening_expected"]
_COUNTY = re.compile(r"\b(county|parish)\b", re.I)


def rank_key(f: dict, sources: dict[str, Source]):
    """Most authoritative tier first; within a tier, the most recent dated source; undated sources last."""
    s = sources[f["source_id"]]
    return (s.tier, -(s.pub_date.toordinal() if s.pub_date else 0), f["id"])


def period_end(d: date, precision: str | None) -> date:
    """Last day a date can mean: "April 2027" -> 2027-04-30, "2027" -> 2027-12-31."""
    if precision == "year":
        return date(d.year, 12, 31)
    if precision == "month":
        return date(d.year, d.month, monthrange(d.year, d.month)[1])
    return d


def _activity(d: dict, as_of: date) -> tuple[bool, str | None]:
    start, end = d.get("start_date"), d.get("end_date")
    latest_start = period_end(start, d.get("start_date_precision")) if start else d["last_verified"].date()
    if d["policy_type"] == "ballot_measure_pending" and start and start < as_of:
        return False, "the vote date has passed; result not recorded"
    if start and start > as_of:
        return (d["policy_type"] == "ballot_measure_pending"), "not in force yet"
    if end:
        if period_end(end, d.get("end_date_precision")) < as_of:
            return False, "ended"
        return True, None
    days = duration_days(d.get("duration"))
    # With no stated start, it began no later than the day we read it, so it has ended once the length has passed since.
    if days and latest_start + timedelta(days=days) < as_of:
        return False, f"stated duration ({d['duration']}) has run out; no extension on record"
    return True, None


def _locate(jurisdiction: str, usps: str) -> tuple[str | None, str | None]:
    """-> (county GEOID if the jurisdiction is a county, GEOID of the county containing it)."""
    if _COUNTY.search(jurisdiction):
        hit = geo.county_point(jurisdiction, usps)
        return (hit[3], hit[3]) if hit else (None, None)
    hit = geocode.place_point(re.sub(r"\bcharter township\b", "Township", jurisdiction, flags=re.I), usps)
    cty = geo.county_for(hit[0], hit[1]) if hit else None
    return None, (cty["GEOID"] if cty else None)


def build(facts: list[dict], sources: dict[str, Source], as_of: date) -> tuple[list[Policy], list[str]]:
    by_target: dict[str, list[dict]] = defaultdict(list)
    for f in facts:
        if f["target"].startswith(POLICY_PREFIXES):
            by_target[f["target"]].append(f)
    out, notes = [], []
    for target, fs in sorted(by_target.items()):
        prefix, usps, _ = target.split(":", 2)
        level = "state" if prefix == "policy" else "local"
        fs = sorted(fs, key=lambda f: rank_key(f, sources))
        d: dict = {"id": target, "level": level, "state": usps, "exemption": [], "conflicts": []}
        fsrc: dict[str, list[str]] = defaultdict(list)
        seen: dict[str, list[dict]] = defaultdict(list)
        for f in fs:
            fld, v = f["field"], f["value"]
            seen[fld].append(f)
            if fld == "exemption":
                if v not in d["exemption"]:
                    d["exemption"].append(v)
                fsrc[fld].append(f["source_id"])
                continue
            shown = seen[fld][0]["value"]
            if len(seen[fld]) == 1 and fld != "state":
                if fld in ("start_date", "end_date"):
                    d[fld], prec = parse_date_value(v)
                    d[f"{fld}_precision"] = None if prec == "day" else prec
                    if fld == "start_date":
                        d["start_date_is_expected"] = bool(f.get("expected"))
                elif fld == "min_mw":
                    d[fld] = float(v)
                else:
                    d[fld] = v
            if str(v) == str(shown):
                fsrc[fld].append(f["source_id"])
        missing = [k for k in (("policy_type", "jurisdiction") if level == "local" else ("policy_type",)) if k not in d]
        if missing:
            notes.append(f"{target}: not used, no verified {' or '.join(missing)}")
            continue
        for fld, items in seen.items():
            if fld not in ("exemption", "state", "scope") and len({str(f["value"]) for f in items}) > 1:
                d["conflicts"].append(Conflict(
                    field=fld, displayed_source_id=items[0]["source_id"],
                    values=[ConflictValue(value=f["value"], source_id=f["source_id"]) for f in items]))
        if level == "local":
            d["fips"], d["county_fips"] = _locate(d["jurisdiction"], usps)
            if not d["county_fips"]:
                notes.append(f"{target}: {d['jurisdiction']} not matched to a county; not shaded on the map")
        d["field_sources"] = {k: sorted(set(v)) for k, v in fsrc.items()}
        d["source_ids"] = list(dict.fromkeys(f["source_id"] for f in fs))
        d["last_verified"] = max(datetime.fromisoformat(f["applied_at"]) for f in fs)
        d["active"], d["active_note"] = _activity(d, as_of)
        out.append(Policy.model_validate(d))
    return out, notes


def state_layer(policies: list[Policy], reviewed: dict[str, str] | None = None) -> dict[str, dict]:
    """Per state: the headline status plus every action on record. `reviewed` lists states a research run
    searched without finding a statewide action ("none_known"); a state in neither place is absent,
    which the site shows as "not reviewed yet"."""
    if reviewed is None:
        reviewed = json.loads((CONFIG / "state_policy.json").read_text(encoding="utf-8")).get("reviewed_none_found", {})
    out: dict[str, dict] = {usps: {"status": "none_known", "as_of": day, "actions": [], "source_ids": []}
                            for usps, day in reviewed.items()}
    by_state: dict[str, list[Policy]] = defaultdict(list)
    for p in policies:
        if p.level == "state":
            by_state[p.state].append(p)
    for usps, ps in by_state.items():
        ps.sort(key=lambda p: (not p.active, STATE_ORDER.index(p.policy_type), p.id))
        top = ps[0]
        out[usps] = {
            "status": top.policy_type if top.active else "none_known",
            "as_of": max(p.last_verified for p in ps).date().isoformat(),
            "actions": [p.model_dump(mode="json", exclude_none=True) for p in ps],
            "source_ids": top.source_ids if top.active else [],
        }
        if top.active:
            out[usps] |= {k: v for k, v in {
                "scope": top.scope,
                "effective_date": top.start_date.isoformat() if top.start_date else None,
                "end_date": top.end_date.isoformat() if top.end_date else None}.items() if v}
    return out
