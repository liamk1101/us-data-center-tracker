"""Match a signal to tracked pipeline projects with fixed rules (no model, no guessing).

Rules, strongest first. All need a data center context; place and company rules also need a known state:
  name            the project's own name or alias appears                                         0.95 / 0.85
  company+place   its developer, operator, owner or end user, and its town or county             0.85
                  (0.50 when the same company also has an operating site there: it may be about that one)
  town            its town, when it is the only tracked pipeline project there                   0.70
  county          its county ("Louisa County"), when it is the only tracked one there            0.60
  company+state   its company and its state, both in the headline, when that company has one
                  tracked pipeline project in the state                                         0.50
When several tracked projects share the place, none is picked: the place is recorded instead. When the
article could concern more than one state, a place match is capped at 0.50, too weak to raise a flag.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from rapidfuzz import fuzz

from tracker.signals.common import DATA_CENTER, named_states

PIPELINE = {"planned", "under_construction"}
GENERIC = set("""data center centers centre centres datacenter campus campuses project projects building buildings phase
technology tech technologies park parks digital the of and at in north south east west northeast northwest southeast southwest
county city town township development developments industrial business facility site expansion infrastructure ai cloud energy
power land resources group holdings corporate innovation gateway hub""".split())
COMPANY_SUFFIX = re.compile(r"\b(llc|inc|corp|corporation|co|company|lp|llp|ltd|holdings|group|data cent(?:er|re)s?|datacenters?|"
                            r"infrastructure|realty|development|developments|services|partners|properties|ventures|management)\b\.?", re.I)
COMPANY_ALIAS = {"amazon web services": ["amazon", "aws"], "amazon data services": ["amazon", "aws"], "amazon": ["aws"],
                 "meta platforms": ["meta"], "alphabet": ["google"]}


# Town names that are also ordinary words, people or companies count only next to a civic word.
AMBIGUOUS_TOWNS = {"claude", "union", "delta", "temple", "douglas", "warren", "vernon", "hampton", "sharon", "whitney", "dalton",
                   "fairfield", "winston", "augusta", "covington", "lancaster", "springfield", "sterling", "manassas", "sidney", "thomson"}
CIVIC = (r"(?:city|town|township|borough|county|council|councilors|board|supervisors|commission|commissioners|planning|planners|zoning|"
         r"mayor|officials|residents|leaders|voters|neighbors|trustees)")


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower().replace("’", "").replace("'", "")).split())


def has_phrase(hay: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in f" {hay} "


def has_town(hay: str, town: str) -> bool:
    if town in GENERIC:                   # "Center Township" must not match every "data center"
        return bool(re.search(rf"\b{re.escape(town)} (?:city|town|township|twp|borough|boro|village)\b", hay))
    if not re.search(rf"\b{re.escape(town)}\b(?! county)", hay):
        return False
    return town not in AMBIGUOUS_TOWNS or bool(re.search(rf"\b{re.escape(town)} (?!county){CIVIC}\b|\b(?:city|town|township|borough|village) of {re.escape(town)}\b", hay))


def has_county(hay: str, county: str) -> bool:
    base = re.sub(r" county$", "", county)
    return has_phrase(hay, county) or (base != county and bool(re.search(
        rf"\b{re.escape(base)} (?:supervisors|commissioners|county|board of (?:supervisors|commissioners)|board|planning commission|planners)\b", hay)))


def town_base(name: str) -> str:
    n = norm(name)
    n = re.sub(r"^(city|town|village|borough|township) of ", "", n)
    return re.sub(r" (city|town|village|borough|boro|township|twp|charter township)$", "", n) if len(n.split()) > 1 else n


def companies(p: dict) -> set[str]:
    out = set()
    for k in ("developer", "operator", "owner", "end_user"):
        for part in re.split(r"[,/;]| and | with ", p.get(k) or ""):
            full = norm(part)
            if not full:
                continue
            core = norm(COMPANY_SUFFIX.sub(" ", part))
            for name in {full, core, *COMPANY_ALIAS.get(core, []), *COMPANY_ALIAS.get(full, [])}:
                if len(name) >= 3 and not set(name.split()) <= GENERIC:
                    out.add(name)
    return out


@dataclass
class Match:
    project_ids: list[str]
    confidence: float | None = None
    rule: str | None = None
    state: str | None = None
    place: str | None = None


class Matcher:
    def __init__(self, projects: list[dict]):
        self.live = [p for p in projects if p["status"] in PIPELINE]
        self.by_id = {p["id"]: p for p in self.live}
        self.companies = {p["id"]: companies(p) for p in self.live}
        self.towns, self.counties = defaultdict(list), defaultdict(list)
        # A company's operating sites by town and county: news naming both may be about those instead.
        self.operating = defaultdict(set)
        for p in projects:
            if p["status"] == "operating":
                for where in (town_base(p.get("municipality") or ""), norm(p.get("county") or "")):
                    if where:
                        self.operating[(p["state"], where)] |= companies(p)
        for p in self.live:
            if p.get("municipality"):
                self.towns[(p["state"], town_base(p["municipality"]))].append(p["id"])
            if p.get("county"):
                self.counties[(p["state"], norm(p["county"]))].append(p["id"])
        places = {t for _, t in self.towns} | {re.sub(r" county$", "", c) for _, c in self.counties}
        orgs = set().union(*self.companies.values()) if self.companies else set()
        names = defaultdict(set)
        for p in self.live:
            for n in [p.get("name"), *(p.get("aliases") or [])]:
                names[norm(n or "")].add(p["id"])
        self.names = {}
        for n, ids in names.items():
            rest = [w for w in n.split() if w not in GENERIC and not w.isdigit()]
            core = " ".join(rest)
            # Usable only if it points to one project and is more than a place, a company or stock words.
            # "Project <word>" code names qualify as a whole phrase.
            if len(ids) == 1 and len(n) >= 6 and len(n.split()) >= 2 and rest and core not in places and core not in orgs:
                self.names[n] = next(iter(ids))
        # A code in brackets is a name too: "Pennsylvania Digital 1 (PAX-1)" is called PAX-1 in the news.
        codes = defaultdict(set)
        for p in self.live:
            for code in re.findall(r"\(([A-Za-z]{3,}[- ]?\d+)\)", p.get("name") or ""):
                codes[norm(code)].add(p["id"])
        self.names.update({n: next(iter(ids)) for n, ids in codes.items() if len(ids) == 1})

    def at(self, state: str, municipality: str | None, county: str | None) -> list[str]:
        """Tracked pipeline projects in a town or, for a county page, anywhere in the county."""
        if municipality:
            return list(self.towns.get((state, town_base(municipality)), []))
        return list(self.counties.get((state, norm(county or "")), []))

    def match(self, text: str, states: set[str] | None = None, about_data_center: bool = False) -> Match:
        hay = norm(text)
        states = states or set()
        if not (about_data_center or DATA_CENTER.search(text)):
            return Match([])
        hits = {}
        for n, pid in self.names.items():
            if states and self.by_id[pid]["state"] not in states:
                continue
            if has_phrase(hay, n):
                # With no state to confirm it, a code name alone is weaker evidence.
                weak = re.fullmatch(r"project \w+", n)
                hits[pid] = max(hits.get(pid, 0), 0.95 if states else 0.55 if weak else 0.85)
            elif len(n) >= 12 and fuzz.partial_ratio(n, hay) >= 94 and has_phrase(hay, n.split()[0]):
                hits[pid] = max(hits.get(pid, 0), 0.85)
        if hits and not (len(hits) > 1 and not states):
            top = max(hits.values())
            ids = sorted(p for p, c in hits.items() if c == top)
            return Match(ids, top, "name", self.by_id[ids[0]]["state"], self._place(ids[0]))
        if not states:
            return Match([])

        found = [(st, t, ids, 0.70, "town") for (st, t), ids in self.towns.items() if st in states and len(t) >= 4 and has_town(hay, t)]
        found += [(st, c, ids, 0.60, "county") for (st, c), ids in self.counties.items() if st in states and has_county(hay, c)]
        both = sorted({i for _, _, ids, _, _ in found for i in ids if any(has_phrase(hay, o) for o in self.companies[i])})
        if both:
            if len(both) == 1:
                p = self.by_id[both[0]]
                running = self.operating[(p["state"], town_base(p.get("municipality") or ""))] | self.operating[(p["state"], norm(p.get("county") or ""))]
                sure = not any(has_phrase(hay, o) for o in running)
                return Match(both, 0.85 if sure and len(states) == 1 else 0.5, "company+place", self.by_id[both[0]]["state"], self._place(both[0]))
            return Match([], None, f"company+place: {len(both)} tracked projects", self.by_id[both[0]]["state"], self._place(both[0]))
        if found:
            if len({st for st, *_ in found}) > 1:            # the same place name in two candidate states
                return Match([])
            found.sort(key=lambda f: -f[3])
            st, _, ids, conf, rule = found[0]
            if len(ids) == 1:
                return Match(list(ids), conf if len(states) == 1 else 0.5, rule, st, self._place(ids[0]))
            return Match([], None, f"{rule}: {len(ids)} tracked projects", st, self._place(ids[0], rule))
        owned = defaultdict(set)
        for p in self.live:
            if p["state"] in states and len(states) == 1 and named_states(text) == states and any(has_phrase(hay, o) for o in self.companies[p["id"]]):
                owned[p["state"]].add(p["id"])
        for st, ids in owned.items():
            if len(ids) == 1:
                return Match(sorted(ids), 0.50, "company+state", st, self._place(next(iter(ids))))
        return Match([])

    def _place(self, pid: str, rule: str | None = None) -> str | None:
        p = self.by_id[pid]
        where = p.get("county") if rule == "county" else (p.get("municipality") or p.get("county"))
        return f"{where}, {p['state']}" if where else p["state"]
