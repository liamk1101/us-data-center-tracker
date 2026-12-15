"""Rule-based risk indicator (brief section 4). 0-100, NOT a probability.

- Applies only to planned and under-construction projects.
- Every component cites its evidence: no source, no points.
- An input no source states scores 0 and is listed in `risk_unknown_inputs`, which lowers `data_completeness`.
- Weights, caps and tiers come from config/risk_config.yaml; the rules are explained in docs/METHODOLOGY.md.
- `as_of` is the date the project is scored on; the backtest passes the day before each decision.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

import yaml

from tracker import geocode
from tracker.config import CONFIG
from tracker.models import Policy, Project, RiskComponent, Source
from tracker.policies import period_end
from tracker.qa import company_key

# The inputs behind the factors. data_completeness = share of these that a source states.
INPUTS = ["state_policy", "local_policy", "zoning_path", "approval_status", "opposition", "end_user",
          "site_control", "power_status", "application_status", "milestones"]
DISCRETIONARY = {"rezoning", "conditional_use", "annexation"}
APPROVED_STAGES = {"approved", "permits_issued", "site_work", "vertical", "energized"}
MILESTONES = ("announced_date", "application_date", "approval_date", "construction_start_date", "construction_end_date",
              "energization_date")
STALE_DAYS = 548      # 18 months
MAP_PUBLISHERS = ("OpenStreetMap", "Pacific Northwest National Laboratory", "PNNL")
STATE_FACTOR = {
    "in_effect_pause": "statewide_pause_in_effect", "existing_pause": "existing_state_pause_applies",
    "pledged_pause": "pause_pledged_by_governor", "conditional_moratorium_pledged": "conditional_moratorium",
    "tax_incentive_pause": "state_tax_incentive_pause", "tightening_expected": "utility_or_permitting_tightening",
}
_RESOLVED = re.compile(r"dismiss|settled|resolved|dropped|concluded", re.I)
_ISSUED = re.compile(r"\b(issued|approved|granted|final|acknowledged|authorized)\b", re.I)
_LOCAL_AGENCY = re.compile(r"\b(city|county|town|township|borough|village|parish)\b", re.I)


@lru_cache
def config() -> dict:
    return yaml.safe_load((CONFIG / "risk_config.yaml").read_text(encoding="utf-8"))


@dataclass
class Result:
    score: float
    tier: str
    components: list[RiskComponent]
    completeness: float
    unknown: list[str]
    notes: list[str] = field(default_factory=list)


def tier_of(score: float, cfg: dict) -> str:
    return max((lo, name) for name, lo in cfg["tiers"].items() if score >= lo)[1]


# ------------------------------------------------------------------ facts about the project

def is_approved(p: Project, as_of: date) -> bool:
    return (p.status == "under_construction" or p.stage in APPROVED_STAGES
            or bool(p.approval_date and not p.approval_date_is_expected and p.approval_date <= as_of))


def has_application(p: Project) -> bool:
    return bool(p.application_date or p.permits or p.approval_date or p.stage in APPROVED_STAGES | {"application_filed"}
                or p.status == "under_construction")


def src(p: Project, *fields: str) -> list[str]:
    out: list[str] = []
    for f in fields:
        for s in p.field_sources.get(f, []):
            if s not in out:
                out.append(s)
    return out


def state_permits_held(p: Project) -> list[str]:
    """Sources for issued state permits, or [] when none is issued or one is still pending."""
    state = [x for x in p.permits if not _LOCAL_AGENCY.search(x.agency)]
    if not state or any(not _ISSUED.search(x.status) for x in state):
        return []
    return [x.source_id for x in state]


# ------------------------------------------------------------------ does a local restriction cover the site?

def _norm_place(name: str) -> tuple[str, str | None]:
    n = re.sub(r"\bcharter township\b", "township", name.lower())
    n = re.sub(r"\btwp\.?(?=\s|$)", "township", n)
    n = re.sub(r"\bboro\.?(?=\s|$)", "borough", n)
    m = re.match(r"^(city|town|village|borough|township) of\s+(.+)$", n)
    if m:
        return m.group(2).strip(), m.group(1)
    m = re.match(r"^(.+?)\s+(city|town|village|borough|township)$", n)
    return (m.group(1).strip(), m.group(2)) if m else (n.strip(), None)


@lru_cache(maxsize=None)
def incorporated(name: str, usps: str) -> bool:
    """True when the Census files list an incorporated place of this name in the state (it zones for itself)."""
    base, kind = _norm_place(name)
    if kind == "township":
        return False
    c = geocode.gazetteer_candidates().get((usps, base), [])
    return any(x[3] == geocode.SOURCE_GAZETTEER and not x[2].endswith(" CDP") for x in c)


def covers(policy: Policy, p: Project) -> bool:
    """Jurisdictions are matched by name, never by distance: an approximate dot proves nothing."""
    if policy.level != "local" or policy.state != p.state or not policy.jurisdiction:
        return False
    if policy.fips:                                   # a county: covers its unincorporated area
        same = (p.county_fips == policy.fips or
                geocode._norm_county(p.county) == geocode._norm_county(policy.jurisdiction))
        return same and not (p.municipality and incorporated(p.municipality, p.state))
    if not p.municipality:
        return False
    (a, ka), (b, kb) = _norm_place(policy.jurisdiction), _norm_place(p.municipality)
    if a != b or (ka and kb and (ka == "township") != (kb == "township")):
        return False
    # Township names repeat within a state: when both counties are known they must agree.
    return not (policy.county_fips and p.county_fips and policy.county_fips != p.county_fips)


def exempt(policy: Policy, p: Project, as_of: date) -> str | None:
    """Why the project falls outside the restriction, or None."""
    if p.status == "under_construction":
        return "already under construction"
    if "approved_projects" in policy.exemption and is_approved(p, as_of):
        return "approved projects are exempt"
    if "by_right_projects" in policy.exemption and (p.zoning_path == "by_right" or is_approved(p, as_of)):
        return "needs no further board vote"
    if "pending_applications" in policy.exemption and has_application(p) and (
            not policy.start_date or not p.application_date or p.application_date <= policy.start_date):
        return "applications already filed are exempt"
    return None


# ------------------------------------------------------------------ scoring

def prior_stops(p: Project, stopped: list[Project], as_of: date) -> list[tuple[Project, str]]:
    """Stopped records at the same site, or by the same developer in the same county."""
    mine = {company_key(p.developer), company_key(p.operator), company_key(p.owner)} - {None}
    out = []
    for s in stopped:
        if s.id == p.id or s.state != p.state or (s.decision_date and s.decision_date > as_of):
            continue
        theirs = {company_key(s.developer), company_key(s.operator), company_key(s.owner)} - {None}
        if mine & theirs and p.county_fips and p.county_fips == s.county_fips:
            out.append((s, "same developer in the same county"))
    return out


def score(p: Project, policies: list[Policy], sources: dict[str, Source], as_of: date,
          stopped: list[Project] = (), reviewed_states: set[str] = frozenset(), cfg: dict | None = None) -> Result | None:
    cfg = cfg or config()
    if p.status not in cfg["applies_to_status"]:
        return None
    known: set[str] = set()
    raw: dict[str, list[tuple[str, float, list[str], str]]] = {g: [] for g in cfg["groups"]}
    weights = {g: v["factors"] for g, v in cfg["groups"].items()}

    def add(group: str, factor: str, evidence: list[str], note: str, weight: float | None = None):
        ev = [e for e in dict.fromkeys(evidence) if e in sources]
        pts = weights[group][factor] if weight is None else weight
        if ev and not any(r[0] == factor for r in raw[group]):     # no source, no points; a factor counts once
            raw[group].append((factor, pts, ev, note))

    # --- State policy
    state = [x for x in policies if x.level == "state" and x.state == p.state]
    if state or p.state in reviewed_states:
        known.add("state_policy")
    grid_pause, undecided = None, False
    mw = p.mw_facility if p.mw_facility is not None else p.mw_it
    for x in sorted(state, key=lambda x: x.id):
        if not x.active:
            continue
        if x.min_mw is not None and (mw is None or mw < x.min_mw):
            # Whether it applies depends on a size nobody has stated, unless the same factor applies anyway.
            undecided |= mw is None and x.policy_type != "grid_energization_pause" and not any(
                y.active and y.min_mw is None and y.policy_type == x.policy_type for y in state)
            continue
        if x.policy_type == "grid_energization_pause":
            grid_pause = x
            continue
        why = exempt(x, p, as_of) if x.exemption else None
        if why:
            continue
        add("state_policy", STATE_FACTOR[x.policy_type], x.source_ids, x.scope or "")
    if undecided:
        known.discard("state_policy")
    permits = state_permits_held(p)
    if raw["state_policy"] and permits and p.power_status in ("secured", "energized"):
        half = cfg["groups"]["state_policy"]["mitigant_state_permits_and_power_secured"]
        raw["state_policy"] = [(f, w * half, e + [s for s in permits + src(p, "power_status") if s not in e],
                                (n + "; " if n else "") + "halved: holds its state permits and secured power")
                               for f, w, e, n in raw["state_policy"]]

    # --- Local policy
    local = [x for x in policies if covers(x, p)]
    if local:
        known.add("local_policy")
    where = src(p, "municipality") or src(p, "county", "county_fips")
    # When a missing fact decides how far a restriction reaches, the lowest reading counts and the input stays unknown.
    settled = True
    for x in sorted(local, key=lambda x: (x.policy_type != "ban", x.id)):
        if not x.active and x.policy_type != "ballot_measure_pending":
            continue
        if x.min_mw is not None and (mw is None or mw < x.min_mw):
            settled &= mw is not None
            continue
        label = f"{x.jurisdiction}: {x.scope}" if x.scope else x.jurisdiction
        if x.policy_type in ("ban", "moratorium"):
            why = exempt(x, p, as_of)
            if not why and is_approved(p, as_of):
                why, settled = "counted at the exempt rate: no source states whether it reaches projects already approved", False
            elif not why and "by_right_projects" in x.exemption and p.zoning_path not in DISCRETIONARY:
                why, settled = "counted at the exempt rate: no source states whether the project needs a board vote", False
            if why:
                add("local", "local_moratorium_grandfathered_or_exempt", x.source_ids + where, f"{label} ({why})")
            elif x.policy_type == "ban":
                add("local", "local_ban_covers_site", x.source_ids + where, label)
            else:
                add("local", "local_moratorium_active", x.source_ids + where, label)
        elif x.active:
            add("local", "local_ballot_measure_restricting", x.source_ids + where, label)
    if not settled:
        known.discard("local_policy")
    approved = is_approved(p, as_of)
    if p.zoning_path and p.zoning_path != "unknown":
        known.add("zoning_path")
    if approved or p.stage or p.application_date:
        known.add("approval_status")
    if p.zoning_path in DISCRETIONARY and not approved and (p.stage or p.application_date):
        add("local", "discretionary_approval_not_granted", src(p, "zoning_path", "stage", "application_date"),
            f"needs {p.zoning_path.replace('_', ' ')}; not granted as of this date")
    if p.prior_denial:
        add("local", "prior_denial_or_withdrawal", src(p, "prior_denial"), p.prior_denial)
    for s, why in prior_stops(p, list(stopped), as_of):
        add("local", "prior_denial_or_withdrawal", src(s, "status"), f"{s.name or 'earlier project'} stopped; {why}")

    # --- Opposition and legal
    if p.opposition_groups or p.officials_opposed is not None or p.litigation:
        known.add("opposition")
    if p.opposition_groups:
        add("opposition_legal", "organized_opposition_group", src(p, "opposition_groups"), ", ".join(p.opposition_groups))
    if p.officials_opposed:
        add("opposition_legal", "opposing_resolution_or_officials", src(p, "officials_opposed"), "")
    open_suits = [x for x in p.litigation if not _RESOLVED.search(f"{x.status} {x.description}")]
    if open_suits:
        add("opposition_legal", "litigation_pending", [x.source_id for x in open_suits], open_suits[0].description)

    # --- Project fundamentals
    self_use = set(cfg.get("self_use_operators", []))
    if p.end_user or {company_key(p.operator), company_key(p.owner), company_key(p.developer)} & self_use:
        known.add("end_user")
    elif p.end_user_disclosed is False:
        known.add("end_user")
        add("fundamentals", "no_disclosed_end_user", src(p, "end_user_disclosed"), "a source says the end user is not named")
    if p.site_control and p.site_control != "unknown":
        known.add("site_control")
        if p.site_control == "none":
            add("fundamentals", "no_site_control", src(p, "site_control"), "the developer has not bought or contracted for the land")
    if p.power_status:
        known.add("power_status")
        if p.power_status in ("in_queue", "not_secured", "paused"):
            add("fundamentals", "power_not_secured", src(p, "power_status"), p.power_status.replace("_", " "))
    if grid_pause and p.power_status != "energized" and p.iso_rto and p.iso_rto.upper() in (grid_pause.scope or "").upper():
        known.add("power_status")
        add("fundamentals", "power_not_secured", grid_pause.source_ids + src(p, "iso_rto"), grid_pause.scope or "")
    if has_application(p) or p.stage:
        known.add("application_status")
    if p.stage == "announced" and p.status == "planned" and not has_application(p):
        add("fundamentals", "no_permit_application", src(p, "stage"), "announced only; no application on record")
    # A date given only as a month or year counts from the end of that period, so "2025" is never read as Jan 1.
    def latest(d: date, precision: str | None) -> date | None:
        return min(period_end(d, precision), as_of) if d <= as_of else None
    dated = [(latest(getattr(p, f), getattr(p, f"{f}_precision")), src(p, f))
             for f in MILESTONES if getattr(p, f) and not getattr(p, f"{f}_is_expected")]
    dated += [(latest(x.date, None), [x.source_id]) for x in p.permits if x.date]
    # A document that states the project's status or stage shows where it stood on its own date.
    dated += [(latest(sources[s].pub_date, sources[s].pub_date_precision), [s])
              for s in src(p, "status", "stage", "status_detail")
              if s in sources and sources[s].kind == "document" and sources[s].pub_date]
    # So does a dated observation of the site (Epoch AI's timeline). A map extract's own date is not one.
    if p.status_as_of and not any(sources[s].publisher.startswith(MAP_PUBLISHERS) for s in src(p, "status") if s in sources):
        dated.append((latest(p.status_as_of, None), src(p, "status_as_of", "status")))
    dated = [x for x in dated if x[0]]
    if dated:
        known.add("milestones")
        last, ev = max(dated, key=lambda x: x[0])
        if last < as_of - timedelta(days=STALE_DAYS):
            add("fundamentals", "no_milestone_18_months", ev, f"latest documented milestone: {last.isoformat()}")

    # --- Caps: list the largest factors first; what exceeds the group cap is shown but not counted
    comps: list[RiskComponent] = []
    total = 0.0
    for g, rows in raw.items():
        room = cfg["groups"][g]["cap"]
        for f, w, ev, note in sorted(rows, key=lambda r: (-r[1], r[0])):
            pts = min(w, room)
            room -= pts
            if pts < w:
                note = (note + "; " if note else "") + f"worth {w:g}, {pts:g} counted (group maximum {cfg['groups'][g]['cap']})"
            comps.append(RiskComponent(factor=f, group=g, points=pts, evidence_source_ids=ev, note=note or None))
            total += pts

    # --- Mitigants
    mit = cfg["mitigants"]
    if p.status == "under_construction" and (p.power_status == "energized" or (
            p.power_status == "secured" and p.energization_date)):
        comps.append(RiskComponent(factor="under_construction_energization_confirmed", group="mitigants",
                                   points=mit["under_construction_energization_confirmed"],
                                   evidence_source_ids=src(p, "status", "power_status", "energization_date")))
    if p.zoning_path == "by_right":
        comps.append(RiskComponent(factor="by_right_zoning_confirmed", group="mitigants",
                                   points=mit["by_right_zoning_confirmed"], evidence_source_ids=src(p, "zoning_path")))
    total = max(0.0, min(100.0, total + sum(c.points for c in comps if c.group == "mitigants")))
    unknown = [i for i in INPUTS if i not in known]
    return Result(score=round(total, 1), tier=tier_of(total, cfg), components=comps,
                  completeness=round(1 - len(unknown) / len(INPUTS), 2), unknown=unknown)


def apply(projects: list[Project], policies: list[Policy], sources: dict[str, Source], as_of: date,
          reviewed_states: set[str] = frozenset()) -> None:
    """Score every pipeline project in place and link the local restrictions that cover it."""
    stopped = [p for p in projects if p.status == "stopped"]
    for p in projects:
        p.local_moratorium_ids = sorted(x.id for x in policies if covers(x, p))
        r = score(p, policies, sources, as_of, stopped, reviewed_states)
        p.risk_score = r.score if r else None
        p.risk_tier = r.tier if r else None
        p.risk_components = r.components if r else []
        p.risk_unknown_inputs = r.unknown if r else []
        p.data_completeness = r.completeness if r else None
