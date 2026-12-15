"""Backtest (brief section 4.4): score known stopped projects with only what was true before each decision.

Run: python -m tracker backtest      (writes data/master/backtest.json and the tables in docs/BACKTEST.md)

Two readings of "before the decision", both the day before it:
- dated:     the fact was already true then (its fact_date, or a stated event date, is earlier), even if the
             document we cite for it was published later. This is the brief's test.
- published: the document itself was published before the decision. Stricter: no hindsight in the source.
The outcome itself (status, status_detail, decision_date) is never used. The live engine does the scoring.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from tracker import geo, policies
from tracker.config import CONFIG, MASTER
from tracker.models import DATED_FIELDS, Litigation, Permit, Project, Source
from tracker.research import EXPECTED_FLAG, LIST_FIELDS, _coerce, _date
from tracker.risk import engine
from tracker.store import RESEARCH_FACTS, SOURCES, read_jsonl
from tracker.verify.gate import POLICY_PREFIXES, parse_date_value

OUT = MASTER / "backtest.json"
DOC = Path(__file__).resolve().parents[2] / "docs" / "BACKTEST.md"
OUTCOME = {"status", "status_detail", "decision_date", "cost_disclosed_usd", "cost_basis", "cost_announced_date"}
# Who and where a project is does not change with time, so these are used whenever they were published.
TIMELESS = {"name", "aliases", "developer", "operator", "owner", "state", "county", "municipality", "address"}
CASES = [
    ("new:delhi-township-mi", "Holt Economic Opportunity Park, Delhi Township, MI"),
    ("new:rock-forge-ga", "Project Rock Forge, Rockdale County, GA"),
    ("new:westfield-ma", "Servistar campus, Westfield, MA"),
    ("new:wildcat-ridge-pa", "Wildcat Ridge, Archbald, PA"),
    ("new:trident-aurora-co", "Trident, Aurora, CO"),
    ("new:brighton-co", "Brighton campus, Brighton, CO"),
    ("new:va-technology-park-va", "Virginia Technology Park, Frederick County, VA"),
]
MODES = ("dated", "published")


def event_date(f: dict, starts: dict[str, date]) -> date | None:
    """The day a fact was already true, when a source states it."""
    if f.get("fact_date"):
        return date.fromisoformat(f["fact_date"])
    if f["target"].startswith(POLICY_PREFIXES):
        return starts.get(f["target"])
    if f["field"] in DATED_FIELDS and not f.get("expected"):
        d, prec = parse_date_value(f["value"])
        return policies.period_end(d, prec)
    return None


def known_before(f: dict, sources: dict[str, Source], cutoff: date, mode: str, starts: dict[str, date]) -> bool:
    s = sources[f["source_id"]]
    pub = policies.period_end(s.pub_date, s.pub_date_precision) if s.pub_date else None
    if pub and pub < cutoff:
        return True
    ev = event_date(f, starts)
    return mode == "dated" and ev is not None and ev < cutoff


def as_project(target: str, facts: list[dict], sources: dict[str, Source]) -> Project:
    """The project as a planned one, from the given facts only."""
    facts = sorted(facts, key=lambda f: policies.rank_key(f, sources))
    d: dict = {"id": target, "lat": 0.0, "lon": 0.0, "location_precision": "county", "status": "planned",
               "permits": [], "litigation": []}
    fsrc: dict[str, list[str]] = defaultdict(list)
    for f in facts:
        fld, v, sid = f["field"], f["value"], f["source_id"]
        if fld == "permits":
            d["permits"].append(Permit(type=v["type"], agency=v["agency"], status=v["status"], date=_date(v.get("date")), source_id=sid))
        elif fld == "litigation":
            lv = v if isinstance(v, dict) else {"description": str(v), "status": "as described in source"}
            d["litigation"].append(Litigation(description=lv["description"], status=lv["status"], date=_date(lv.get("date")), source_id=sid))
        elif fld in LIST_FIELDS:
            d.setdefault(fld, [])
            d[fld] += [x for x in (v if isinstance(v, list) else [v]) if x not in d[fld]]
        elif fld not in d:
            d[fld] = _coerce(fld, v)
            if fld in DATED_FIELDS:
                d[f"{fld}_precision"] = parse_date_value(v)[1]
            if fld in EXPECTED_FLAG:
                d[f"{fld}_is_expected"] = bool(f.get("expected"))
        elif str(d[fld]) != str(_coerce(fld, v)):
            continue
        fsrc[fld].append(sid)
    if d.get("county"):
        hit = geo.county_point(d["county"], d["state"])
        if hit:
            d["county_fips"] = hit[3]
            fsrc["county_fips"] = fsrc["county"]
    d["field_sources"] = dict(fsrc)
    return Project.model_validate(d)


@dataclass
class Case:
    target: str
    label: str
    decision: date | None = None
    latest_possible: bool = False      # the decision came on or before this date; no source gives the day
    error: str | None = None
    results: dict = None


def run() -> list[Case]:
    facts = read_jsonl(RESEARCH_FACTS)
    sources = {s.id: s for s in read_jsonl(SOURCES, Source)}
    reviewed = set(json.loads((CONFIG / "state_policy.json").read_text(encoding="utf-8"))["reviewed_none_found"])
    pol = [f for f in facts if f["target"].startswith(POLICY_PREFIXES)]
    starts: dict[str, date] = {}
    for f in pol:
        if f["field"] == "start_date" and not f.get("expected"):
            d, prec = parse_date_value(f["value"])
            end = policies.period_end(d, prec)
            starts[f["target"]] = max(end, starts.get(f["target"], end))
    out = []
    for target, label in CASES:
        mine = [f for f in facts if f["target"] == target]
        case = Case(target, label, results={})
        out.append(case)
        decs = sorted((f for f in mine if f["field"] == "decision_date"), key=lambda f: policies.rank_key(f, sources))
        if decs:
            cutoff = parse_date_value(decs[0]["value"])[0]  # a month-only date counts from its first day
        else:      # no stated day: the first document that reports the outcome is the latest it can have been
            cutoff = min((sources[f["source_id"]].pub_date for f in mine
                          if f["field"] == "status" and sources[f["source_id"]].pub_date), default=None)
            case.latest_possible = True
        if not cutoff:
            case.error = "no confirmed outcome or date"
            continue
        case.decision = cutoff
        as_of = cutoff - timedelta(days=1)
        for mode in MODES:
            usable = [f for f in mine if f["field"] not in OUTCOME
                      and (f["field"] in TIMELESS or known_before(f, sources, cutoff, mode, starts))]
            if not any(f["field"] == "state" for f in usable):
                case.results[mode] = None
                continue
            ps, _ = policies.build([f for f in pol if known_before(f, sources, cutoff, mode, starts)], sources, as_of)
            p = as_project(target, usable, sources)
            r = engine.score(p, ps, sources, as_of, reviewed_states=reviewed)
            case.results[mode] = {
                "score": r.score, "tier": r.tier, "completeness": r.completeness, "unknown": r.unknown,
                "components": [c.model_dump(exclude_none=True) for c in r.components],
                "facts_used": len(usable)}
    return out


def tables(cases: list[Case]) -> str:
    """Markdown tables for docs/BACKTEST.md."""
    def cell(r):
        return f"{r['score']:g}, {r['tier'].capitalize()}" if r else "not scorable"
    rows = ["| Project | Decision | Score (facts true before) | Score (documents published before) | Inputs known |",
            "|---|---|---|---|---|"]
    for c in cases:
        if c.error:
            rows.append(f"| {c.label} | {c.error} | | | |")
            continue
        d = c.results["dated"]
        day = ("by " if c.latest_possible else "") + c.decision.isoformat()
        rows.append(f"| {c.label} | {day} | {cell(d)} | {cell(c.results['published'])} | "
                    f"{d['completeness']:.0%} |" if d else f"| {c.label} | {day} | not scorable | not scorable | |")
    rows += ["", "### Points by project (facts true before the decision)", ""]
    for c in cases:
        d = (c.results or {}).get("dated")
        if not d:
            continue
        rows += [f"**{c.label}**: {d['score']:g} ({d['tier'].capitalize()})", ""]
        if d["components"]:
            rows += ["| Factor | Points | Detail | Sources |", "|---|---|---|---|"]
            for k in d["components"]:
                note = re.sub(r"\s+", " ", k.get("note", "")).replace("|", "/")
                rows.append(f"| {k['factor'].replace('_', ' ').capitalize()} | {k['points']:g} | {note} | {len(k['evidence_source_ids'])} |")
        rows += ["", f"Not known: {', '.join(x.replace('_', ' ') for x in d['unknown']) or 'nothing'}.", ""]
    return "\n".join(rows)


BEGIN, END = "<!-- backtest:begin (generated by `python -m tracker backtest`) -->", "<!-- backtest:end -->"


def write(cases: list[Case]) -> None:
    OUT.write_text(json.dumps([{"target": c.target, "label": c.label, "decision_date": c.decision and c.decision.isoformat(),
                                "decision_date_is_latest_possible": c.latest_possible,
                                "error": c.error, "results": c.results} for c in cases], indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    block = f"{BEGIN}\n{tables(cases)}\n{END}"
    s = DOC.read_text(encoding="utf-8") if DOC.exists() else f"# Backtest\n\n{BEGIN}\n{END}\n"
    s = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda _: block, s, flags=re.S)
    DOC.write_text(s, encoding="utf-8", newline="\n")
