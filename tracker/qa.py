"""Data QA report: python -m tracker qa  ->  review/qa_report.md"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

from tracker.config import MASTER, PUBLISHED, REVIEW
from tracker.daily import safe as cell          # outside text, made safe for a table cell
from tracker.models import Project, fact_fields
from tracker.signals import store

OUT = REVIEW / "qa_report.md"


def _load(name, key):
    p = PUBLISHED / name
    return json.loads(p.read_text(encoding="utf-8"))[key] if p.exists() else None


def _json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def run() -> str:
    projects = [Project.model_validate(p) for p in (_load("projects.json", "projects") or [])]
    sources = _load("sources.json", "sources") or {}
    held = _json(MASTER / "held_back.json", [])
    pending = _json(REVIEW / "pending_human.json", [])
    rejected = _json(REVIEW / "rejected.json", [])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    by_status = Counter(p.status for p in projects)
    by_prec = Counter(p.location_precision for p in projects)
    by_ds = Counter()
    for p in projects:
        kinds = {k.split(":", 1)[0] for k in p.dataset_keys}
        by_ds[" + ".join(sorted(kinds)) or "research"] += 1
    by_state = Counter(p.state for p in projects)
    fields = Counter(k for p in projects for k in fact_fields(p))
    flagged = [p for p in projects if p.review_flags]
    conflicts = [(p.id, p.name, c.field) for p in projects for c in p.conflicts]
    gaps = [(p.id, k) for p in projects for k in fact_fields(p) if not p.field_sources.get(k)]
    pipe = [p for p in projects if p.status in ("planned", "under_construction")]
    names = {p.id: p.name or "(unnamed)" for p in projects}
    sigs = [s for s in store.load() if s.status == "open"]
    on_tracked = sorted((s for s in sigs if s.matched_project_ids), key=lambda s: (s.date, s.id), reverse=True)
    flags = _json(MASTER / "flags.json", {})

    lines = [
        f"# Data QA report", "", f"Generated {now}. {len(projects)} records, {len(sources)} cited sources.", "",
        "## Provenance", "",
        f"- Fields without a source: **{len(gaps)}**" + (f" (e.g. {gaps[:5]})" if gaps else ""),
        f"- Records flagged for human review (possible duplicates): **{len(flagged)}**",
        f"- Fields where sources differ: **{len(conflicts)}**",
        f"- Facts waiting for human confirmation (`python -m tracker review`): **{len(pending)}**",
        f"- Proposed changes rejected by the gate (`review/rejected.json`): **{len(rejected)}**",
        f"- Records held back (no usable location or incomplete): **{len(held)}**",
        f"- Records showing \"Possible stop: unverified\": **{len(flags)}**",
        f"- Open signals: **{len(sigs)}** ({len(on_tracked)} on tracked projects, "
        f"{sum(1 for s in sigs if s.tier is None)} from outlets not yet reviewed and kept off the site)", "",
        "## Records by status", "", table(sorted(by_status.items()), ["Status", "Records"]), "",
        "## Records by origin", "", table(sorted(by_ds.items()), ["Datasets", "Records"]), "",
        "## Location precision", "", table(sorted(by_prec.items(), key=lambda kv: str(kv[0])), ["Precision", "Records"]), "",
        f"Approximate locations (hollow dots): {sum(1 for p in projects if p.location_approximate)}", "",
        "## Pipeline coverage", "",
        f"- Pipeline records (planned + under construction): {len(pipe)}",
        f"- With a disclosed cost: {sum(1 for p in pipe if p.cost_disclosed_usd is not None)}",
        f"- With a third-party cost estimate: {sum(1 for p in pipe if p.cost_estimate_usd is not None)}",
        f"- With MW: {sum(1 for p in pipe if (p.mw_facility or p.mw_it) is not None)}", "",
        "## Pipeline coverage by state", "",
        "Pipeline = planned + under construction. *Researched* = has at least one fact from a cited document "
        "(not only datasets). *Any date* = announced, application, approval, construction start or end "
        "(actual or expected). *Completion* = a construction end date (actual or expected).", "",
        table(coverage_by_state(projects), ["State", "Pipeline", "Researched", "With cost", "With MW", "Any date",
                                            "Completion", "Stopped"]), "",
        "## Field fill rates", "",
        table([(k, v, f"{v / max(1, len(projects)):.0%}") for k, v in sorted(fields.items(), key=lambda kv: -kv[1])],
              ["Field", "Records", "Share"]), "",
        "## Records by state", "", table(sorted(by_state.items(), key=lambda kv: (-kv[1], str(kv[0]))), ["State", "Records"]), "",
    ]
    if flags:
        lines += ["## Possible stops (unverified)", "", table([(i, cell(names.get(i, ""))) for i in sorted(flags)], ["Id", "Name"]), ""]
    if on_tracked:
        lines += ["## Open signals on tracked projects (unverified)", "",
                  table([(s.date, s.keyword_class, cell(s.headline)[:110], s.domain,
                          "; ".join(cell(names.get(i, i)) for i in s.matched_project_ids), s.match_confidence, s.id) for s in on_tracked],
                        ["Date", "Class", "Headline", "Outlet", "Project", "Match", "Signal"]), ""]
    dups = possible_duplicates(projects)
    if dups:
        lines += ["## Possible duplicates (research records near another record of the same company)", "",
                  "Merging is done by a person only (`python -m tracker review`); these are not changed automatically.", "",
                  table(dups, ["Research record", "Name", "Other record", "Other name", "Distance", "Why"]), ""]
    if conflicts:
        lines += ["## Sources differ", "", table(conflicts, ["Id", "Name", "Field"]), ""]
    if flagged:
        lines += ["## Flagged for review", "", table([(p.id, p.name, "; ".join(p.review_flags)) for p in flagged], ["Id", "Name", "Flags"]), ""]
    if held:
        lines += ["## Held back", "", table([(h.get("key"), h.get("name", ""), h.get("reason", "")) for h in held], ["Key", "Name", "Reason"]), ""]
    if rejected:
        lines += ["## Rejected by the gate", "",
                  table([(r["target"], r["field"], str(r["value"])[:40], r["url"][:70], r["reason"]) for r in rejected],
                        ["Target", "Field", "Value", "URL", "Reason"]), ""]
    if pending:
        lines += ["## Waiting for human confirmation", "",
                  table([(r["target"], r["field"], str(r["value"])[:40], r["url"][:70]) for r in pending],
                        ["Target", "Field", "Value", "URL"]), ""]
    text = "\n".join(lines)
    OUT.write_text(text, encoding="utf-8")
    return text


DATE_COVERAGE = ("announced_date", "application_date", "approval_date", "construction_start_date", "construction_end_date")


def coverage_by_state(projects) -> list[tuple]:
    """Phase 2 report: per state, pipeline records and the share with cost, MW and dates."""
    from collections import defaultdict
    groups = defaultdict(list)
    stopped = defaultdict(int)
    for p in projects:
        if p.status in ("planned", "under_construction"):
            groups[p.state].append(p)
        elif p.status == "stopped":
            stopped[p.state] += 1
    pct = lambda n, d: f"{n} ({n / d:.0%})" if d else "0"
    rows = []
    for st in sorted(set(groups) | set(stopped), key=lambda s: (-len(groups.get(s, [])), s)):
        g = groups.get(st, [])
        n = len(g)
        researched = sum(1 for p in g if any(k.startswith("new:") for k in p.dataset_keys)
                         or any(s.startswith("src-") and not s.startswith(("src-osm", "src-pnnl", "src-epoch", "src-census"))
                                for s in p.sources))
        rows.append((st, n, pct(researched, n), pct(sum(1 for p in g if p.cost_disclosed_usd is not None), n),
                     pct(sum(1 for p in g if (p.mw_facility or p.mw_it) is not None), n),
                     pct(sum(1 for p in g if any(getattr(p, f) for f in DATE_COVERAGE)), n),
                     pct(sum(1 for p in g if p.construction_end_date), n), stopped.get(st, 0)))
    return rows


_CO_NOISE = {"inc", "llc", "lp", "corp", "corporation", "company", "co", "the", "data", "center", "centers", "datacenter",
             "datacenters", "services", "service", "management", "holdings", "group", "web", "dc", "us", "usa", "of"}


def company_key(name: str | None) -> str | None:
    """First significant word of a company name: "Amazon Data Services, Inc." -> "amazon"."""
    import re
    words = [w for w in re.findall(r"[a-z0-9]+", (name or "").lower()) if w not in _CO_NOISE]
    return words[0] if words else None


def possible_duplicates(projects, km: float = 2.0) -> list[tuple]:
    """Records created by research that sit within `km` of another record whose developer, operator or owner
    shares a company name, or within 0.5 km of any record."""
    import math

    def dist(a, b):
        la1, lo1, la2, lo2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
        h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        return 2 * 6371.0 * math.asin(math.sqrt(h))

    def cos(p):
        return {k for k in (company_key(p.developer), company_key(p.operator), company_key(p.owner)) if k}

    new = [p for p in projects if p.lat is not None and p.dataset_keys and all(k.startswith("new:") for k in p.dataset_keys)]
    out, seen = [], set()
    for a in new:
        for b in projects:
            if b.id == a.id or b.lat is None or frozenset((a.id, b.id)) in seen:
                continue
            d = dist(a, b)
            same_co = bool(cos(a) & cos(b))
            both_approx = a.location_approximate and b.location_approximate
            # Two approximate points at the same town or county center say nothing unless the company matches.
            if (same_co and d <= km) or (d <= 0.5 and not both_approx):
                seen.add(frozenset((a.id, b.id)))
                why = ("same company" if same_co else "nearby") + ("; both points approximate"
                                                                   if a.location_approximate and b.location_approximate else "")
                out.append((a.id, a.name or "(unnamed)", b.id, b.name or "(unnamed)", f"{d * 1000:,.0f} m", why))
    return sorted(out)
